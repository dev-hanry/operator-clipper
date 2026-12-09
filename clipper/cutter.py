"""Cut worker: spike -> analysis window -> whisper once -> AI (or heuristic) picks the range -> vertical render."""
from __future__ import annotations

import logging
import re
import queue
import shutil
import subprocess
import threading
import time
from datetime import datetime
from pathlib import Path

import json

from . import ai as aimod
from . import notify
from . import captions as caps
from . import edits as editmod
from . import spikes as spk
from . import sources as srcmod
from . import niches
from . import brain as brainmod
from .config import find_bin
from . import platform_utils as pu
from .fonts import load_font as _load_font

W, H = 1080, 1920
FFMPEG = lambda: find_bin("ffmpeg") or "ffmpeg"  # noqa: E731
FFPROBE = lambda: find_bin("ffprobe") or "ffprobe"  # noqa: E731


def probe(path, entries="format=duration:stream=avg_frame_rate,codec_type") -> dict:
    import json
    r = subprocess.run([FFPROBE(), "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", **pu.popen_kwargs(low=False))
    return json.loads(r.stdout or "{}")


def _fps(info) -> float:
    for s in info.get("streams", []):
        if s.get("codec_type") == "video":
            try:
                n, d = s.get("avg_frame_rate", "0/1").split("/")
                return float(n) / float(d) if float(d) else 0.0
            except ValueError:
                return 0.0
    return 0.0


RENDER_SLOTS = threading.BoundedSemaphore(2)   # resized from clip.render_parallel by the Cutter


def _even(v: float) -> int:
    return max(2, int(round(v / 2)) * 2)


def stack_geometry(sw: int, sh: int, facecam, top_min: int = 560, top_max: int = 780):
    """Facecam on top, gameplay below. facecam = [x, y, w, h] fractions. Returns
    (top_h, (cw, ch, cx, cy) facecam crop, (gw, gh, gx, gy) gameplay crop) in source pixels."""
    fx, fy, fw, fh = [float(v) for v in facecam]
    fx, fy, fw, fh = fx * sw, fy * sh, fw * sw, fh * sh
    top_h = _even(min(top_max, max(top_min, W * fh / max(fw, 1))))
    r = W / top_h                                     # target width / height of the top panel
    cx, cy = fx + fw / 2, fy + fh / 2
    if fw / fh > r:
        fh = fw / r
    else:
        fw = fh * r
    if fw > sw:
        fw, fh = sw, sw / r
    if fh > sh:
        fh, fw = sh, sh * r
    x0 = min(max(0.0, cx - fw / 2), sw - fw)
    y0 = min(max(0.0, cy - fh / 2), sh - fh)
    bot_h = H - top_h
    gw = min(sw, sh * W / bot_h)
    gh = gw * bot_h / W
    # centre the gameplay crop, but slide it away from the facecam if they overlap
    gx = (sw - gw) / 2
    if fx < gx + gw and fx + fw > gx:
        gx = min(max(0.0, (fx + fw) if fx < sw / 2 else (fx - gw)), sw - gw)
    gy = (sh - gh) / 2
    return top_h, (_even(fw), _even(fh), int(x0), int(y0)), (_even(gw), _even(gh), int(gx), int(gy))


HEADLINE_VIDEO_Y = 700   # headline layout: top of the full-width 16:9 clip (centre sits a bit below the canvas centre)
MEME_VIDEO_Y, MEME_VIDEO_H = 780, 608   # the full 16:9 frame (no crop: facecams at the edges stay in)


def _zoomed(base: str, zoom_at) -> str:
    """base ends in [base]; with a punch zoom, zoom the whole 1080x1920 picture before any overlay is applied."""
    if zoom_at is None:
        return base
    return base[:-len("[base]")] + f"[base0];[base0]{editmod.zoom_filter(zoom_at, W, H)}[base]"


def build_filter(layout: str, fg_zoom: float, overlays, src_fps: float, src_wh=(1280, 720), facecam=None,
                 hook=None, watermark=None, zoom_at=None) -> tuple[str, int]:
    """Return (filter_complex, caption_center_y). overlays = captions [(png, s, e)] (inputs 1..n);
    hook = (png, w, h) is the last input. Layouts: stack (facecam top, gameplay bottom; falls back to crop
    when no facecam), crop (full-height centre crop), blur (16:9 gameplay over blurred copy), meme, and headline
    (black canvas, headline PNG passed as `hook` above the full 16:9 clip, optional watermark PNG as the input after it).
    zoom_at = clip-time of a punch-in zoom applied to the picture before any text overlay (headline layout: video band only)."""
    fps = "fps=60," if src_fps > 60.5 else ""
    sw, sh = src_wh
    hook_y = 260
    if layout == "stack" and not facecam:
        layout = "crop"
    if layout == "headline":
        vh = _even(W * sh / max(sw, 1))
        vy = HEADLINE_VIDEO_Y
        if zoom_at is not None:
            parts = [f"[0:v]{fps}scale={W}:{vh}:flags=bicubic,{editmod.zoom_filter(zoom_at, W, vh)},"
                     f"pad={W}:{H}:0:{vy}:black[base]"]
        else:
            parts = [f"[0:v]{fps}scale={W}:{vh}:flags=bicubic,pad={W}:{H}:0:{vy}:black[base]"]
        last = "base"
        cy = vy + vh - 100
        for i, (_, s, e) in enumerate(overlays):
            out = f"v{i}"
            parts.append(f"[{last}][{i + 1}:v]overlay=(W-w)/2:{cy}-h/2:enable='between(t,{s:.3f},{e:.3f})'[{out}]")
            last = out
        nxt = len(overlays) + 1
        if hook:
            _png, _hw, hh = hook
            parts.append(f"[{last}][{nxt}:v]overlay=(W-w)/2:{max(40, vy - 40 - hh)}[vh]")
            last = "vh"
            nxt += 1
        if watermark:
            _png, ww, wh = watermark
            parts.append(f"[{last}][{nxt}:v]overlay={W - ww - 20}:{vy + vh - wh - 16}[vw]")
            last = "vw"
        parts.append(f"[{last}]format=yuv420p[vout]")
        return ";".join(parts), cy
    if layout == "meme":
        # black page, meme text block on top (passed as `hook`), gameplay below, like the big meme pages
        base = (f"[0:v]{fps}scale={W}:{MEME_VIDEO_H}:force_original_aspect_ratio=decrease,"
                f"pad={W}:{H}:(ow-iw)/2:{MEME_VIDEO_Y}:black[base]")
        cy = MEME_VIDEO_Y + MEME_VIDEO_H + 140
        parts = [_zoomed(base, zoom_at)]
        last = "base"
        for i, (_, s, e) in enumerate(overlays):
            out = f"v{i}"
            parts.append(f"[{last}][{i + 1}:v]overlay=(W-w)/2:{cy}-h/2:enable='between(t,{s:.3f},{e:.3f})'[{out}]")
            last = out
        if hook:
            _png, _hw, hh = hook
            parts.append(f"[{last}][{len(overlays) + 1}:v]overlay=60:{max(120, MEME_VIDEO_Y - 70 - hh)}[vh]")
            last = "vh"
        parts.append(f"[{last}]format=yuv420p[vout]")
        return ";".join(parts), cy
    if layout == "stack":
        top_h, (cw, ch, cx, cy0), (gw, gh, gx, gy) = stack_geometry(sw, sh, facecam)
        base = (f"[0:v]{fps}split=2[t0][g0];"
                f"[t0]crop={cw}:{ch}:{cx}:{cy0},scale={W}:{top_h}[top];"
                f"[g0]crop={gw}:{gh}:{gx}:{gy},scale={W}:{H - top_h}[bot];"
                f"[top][bot]vstack=inputs=2[base]")
        cy = top_h + int((H - top_h) * 0.70)
        hook_y = top_h  # the hook sits on the seam between facecam and gameplay
    elif layout == "crop":
        base = f"[0:v]{fps}scale=-2:{H},crop={W}:{H}[base]"
        cy = int(H * 0.70)
    else:
        fw = int(round(W * fg_zoom / 2)) * 2
        base = (f"[0:v]{fps}split=2[bg0][fg0];"
                # blur a quarter-size copy and scale it up: looks the same, ~16x less work than blurring 1080x1920
                f"[bg0]scale={W // 4}:{H // 4}:force_original_aspect_ratio=increase,crop={W // 4}:{H // 4},"
                f"gblur=sigma=8,eq=brightness=-0.12:saturation=0.9,scale={W}:{H}:flags=bilinear[bg];"
                f"[fg0]scale={fw}:-2,crop={W}:ih[fg];"
                f"[bg][fg]overlay=0:(H-h)/2[base]")
        cy = 1510
        hook_y = int((H - W * 9 / 16) / 4)
    parts = [_zoomed(base, zoom_at)]
    last = "base"
    for i, (_, s, e) in enumerate(overlays):
        out = f"v{i}"
        parts.append(f"[{last}][{i + 1}:v]overlay=(W-w)/2:{cy}-h/2:enable='between(t,{s:.3f},{e:.3f})'[{out}]")
        last = out
    if hook:
        _png, _hw, hh = hook
        y = max(40, min(H - hh - 40, hook_y - hh // 2))
        parts.append(f"[{last}][{len(overlays) + 1}:v]overlay=(W-w)/2:{y}[vh]")
        last = "vh"
    parts.append(f"[{last}]format=yuv420p[vout]")
    return ";".join(parts), cy


def extract_wav(src, ss: float, dur: float, wav: Path) -> bool:
    r = subprocess.run([FFMPEG(), "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{ss:.3f}", "-t", f"{dur:.3f}",
                        "-i", str(src), "-vn", "-ac", "1", "-ar", "16000", str(wav)], capture_output=True, text=True, encoding="utf-8", errors="replace",
                       **pu.popen_kwargs())
    if r.returncode != 0:
        logging.getLogger("clipper.cutter").warning("wav extract failed: %s", r.stderr[-200:])
    return r.returncode == 0


def _wh(info) -> tuple[int, int]:
    for st in info.get("streams", []):
        if st.get("codec_type") == "video" and st.get("width"):
            return int(st["width"]), int(st["height"])
    return 1280, 720


def pick_layout(cfg, clip_id: str, meme_lines=None, headline=None, niche: str = "") -> str:
    """Rotate looks so the channel doesn't read as one template: clip.layouts = {"stack": 50, "headline": 50}.
    Deterministic per clip id; headline needs headline lines and meme needs meme lines from the AI.
    The niche pack's default layout replaces "stack" only when it is one that exists today ("full" = the full height
    crop); speaker / action / unknown values change nothing (they are built in a later step)."""
    import hashlib
    weights = dict(getattr(cfg.clip, "layouts", {}) or {})
    try:
        alt = niches.layout_name(niches.get(cfg, niche)) if niche is not None else None
    except niches.PackError:
        alt = None
    if alt and alt != "stack":
        weights = {(alt if k == "stack" else k): v for k, v in weights.items()}
    base = alt if alt and alt != "stack" else cfg.clip.layout
    if not weights:
        return base
    if not headline:
        weights.pop("headline", None)
    if not meme_lines:
        weights.pop("meme", None)
    weights = {k: float(v) for k, v in weights.items() if float(v) > 0}
    if not weights:
        return base if base not in ("headline", "meme") else "stack"
    x = int(hashlib.sha1(clip_id.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF * sum(weights.values())
    for k, v in weights.items():
        x -= v
        if x <= 0:
            return k
    return list(weights)[-1]


def render(src: Path, ss: float, dur: float, out_mp4: Path, thumb: Path, work: Path, cfg, words,
           hook_text: str = "", facecam=None, layout: str | None = None, meme_lines=None,
           premise: str = "", headline=None, reactions=None, edit=None, clip_id: str = "", niche: str = "",
           no_ai: bool = False) -> list:
    """Render [ss, ss+dur] of src once. `words` are [(text, start, end)] and `reactions` [{"t", "text"}] already in
    clip time. Returns captions used."""
    ff = FFMPEG()
    work.mkdir(parents=True, exist_ok=True)
    layout = layout or cfg.clip.layout
    keep = niches.keep_together(cfg, niche)      # phrases the caption line breaking never splits (the niche's)
    headline = [l for l in (headline or []) if str(l).strip()]
    meme = layout == "meme" and bool(meme_lines)
    if layout == "meme" and not meme:
        layout = cfg.clip.layout if cfg.clip.layout != "meme" else "stack"
    if layout == "headline" and not headline:
        layout = cfg.clip.layout if cfg.clip.layout != "headline" else "stack"
    head = layout == "headline"
    # meme style: the text block is the hook; captions only if clip.meme_captions
    want_caps = cfg.captions.enabled and (not meme or getattr(cfg.clip, "meme_captions", False))
    if not want_caps:
        capl = []
    elif str(getattr(cfg.captions, "mode", "reactions")).lower() == "reactions":
        if no_ai or not cfg.ai.enabled:
            capl = caps.captions_from_words(words, work, cfg.captions)
        else:
            capl = caps.reaction_captions(reactions, work, cfg.captions, dur)   # no reactions = no captions (never transcripts)
    else:
        capl = caps.captions_from_words(words, work, cfg.captions)
    info = probe(src)
    fps = _fps(info)
    hook = None
    watermark = None
    if head:
        hook = caps.render_headline_png(headline, work / "headline.png", int(getattr(cfg.clip, "headline_font_size", 64)),
                                        font_path=cfg.captions.font, keep_together=keep)
        wm = str(getattr(cfg.clip, "watermark", "") or "").strip()
        if wm:
            watermark = caps.render_watermark_png(wm, work / "watermark.png")
    elif meme:
        hook = caps.render_meme_png(meme_lines, work / "meme.png")
    elif premise and getattr(cfg.clip, "premise", True):
        hook = caps.render_premise_png(premise, work / "premise.png", cfg.captions.font,
                                       int(getattr(cfg.clip, "premise_font_size", 60)), keep_together=keep)
    elif hook_text and getattr(cfg.clip, "hook", True):
        hook = caps.render_hook_png(hook_text, work / "hook.png", cfg.captions.font,
                                    int(getattr(cfg.clip, "hook_font_size", 66)))
    zoom_at = None
    if editmod.wants_zoom(edit):
        zoom_at = max(0.0, min(float(edit.get("payoff_t", 0.0)), max(dur - 1.0, 0.0)))
    flt, _ = build_filter(layout, cfg.clip.fg_zoom, capl, fps, _wh(info), facecam, hook, watermark, zoom_at)
    has_audio = any(st.get("codec_type") == "audio" for st in info.get("streams", []))
    nx = 1 + len(capl) + (1 if hook else 0) + (1 if watermark else 0)
    a_inputs, a_graph, a_applied = [], "", False
    try:
        a_inputs, a_graph, a_applied = editmod.audio_plan(cfg, edit, clip_id or out_mp4.parent.name, dur,
                                                           reactions or [], nx, has_audio, src, ss)
    except Exception as e:  # noqa: BLE001
        logging.getLogger("clipper.cutter").warning("audio edit plan failed, using plain audio: %s", e)
    if edit is not None:
        edit["applied"] = bool(a_applied or zoom_at is not None)
        edit["audio_graph"] = bool(a_graph)
        if not has_audio and edit.get("treatment") != "original":
            edit["note"] = "source has no audio stream: audio edits skipped"

    def build(use_hw: bool) -> list:
        # renders run at low priority (run_encode applies it) so the live recorders (streamlink) always get CPU first
        cmd = [ff, "-hide_banner", "-loglevel", "error", "-y"]
        if use_hw:
            cmd += pu.hwaccel_input_args(cfg, True)
        cmd += ["-ss", f"{ss:.3f}", "-t", f"{dur:.3f}", "-i", str(src)]
        for png, _, _ in capl:
            cmd += ["-i", str(png)]
        if hook:
            cmd += ["-i", str(hook[0])]
        if watermark:
            cmd += ["-i", str(watermark[0])]
        cmd += a_inputs
        if a_graph:
            cmd += ["-filter_complex", flt + ";" + a_graph, "-map", "[vout]", "-map", "[aout]"]
        else:
            cmd += ["-filter_complex", flt, "-map", "[vout]", "-map", "0:a:0?"]
        cmd += pu.video_encoder_args(cfg, use_hw)   # hardware encoder (VideoToolbox/NVENC/QSV/AMF) or libx264
        return cmd + ["-c:a", "aac", "-b:a", "160k", "-t", f"{dur:.3f}", "-movflags", "+faststart", str(out_mp4)]

    with RENDER_SLOTS:
        r = pu.run_encode(cfg, build, "render")   # hardware encoder first, libx264 retry on failure
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg render failed: {r.stderr[-800:]}")
    ts = min(max(dur * 0.55, 0.5), max(dur - 0.5, 0.0))
    subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{ts:.2f}", "-i", str(out_mp4),
                    "-frames:v", "1", "-q:v", "3", str(thumb)], capture_output=True, **pu.popen_kwargs())
    return capl


def make_frame_sheet(src: Path, a_off: float, wlen: float, out: Path, every: float = 10.0,
                     cols: int = 4, width: int = 360) -> list[float]:
    """Contact sheet of the analysis window (one frame every `every` s, time-labelled) for the AI. Returns frame times."""
    from PIL import Image, ImageDraw, ImageFont
    work = out.parent / "frames"
    work.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(pu.low_priority_cmd([FFMPEG(), "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{a_off:.2f}", "-t", f"{wlen:.2f}",
                        "-i", str(src), "-vf", f"fps=1/{every},scale={width}:-2", "-q:v", "5",
                        str(work / "f_%03d.jpg")]), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120, **pu.popen_kwargs())
    files = sorted(work.glob("f_*.jpg"))
    if r.returncode != 0 or not files:
        return []
    ims = [Image.open(f).convert("RGB") for f in files]
    w, h = ims[0].size
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * w, rows * h), (0, 0, 0))
    try:
        font = _load_font("bold", 22)
    except OSError:
        font = ImageFont.load_default()
    times = []
    d = ImageDraw.Draw(sheet)
    for i, im in enumerate(ims):
        x, y = (i % cols) * w, (i // cols) * h
        sheet.paste(im.resize((w, h)), (x, y))
        t = i * every
        times.append(t)
        d.rectangle([x, y, x + 86, y + 30], fill=(0, 0, 0))
        d.text((x + 6, y + 3), f"t={t:.0f}s", fill=(255, 225, 77), font=font)
    sheet.save(out, quality=82)
    shutil.rmtree(work, ignore_errors=True)
    return times


_FACECAM_CACHE: dict[str, tuple[list, float]] = {}


def _local_facecam(cfg, src: Path, at: float):
    """Detect a facecam box locally via MediaPipe (senses.faces) without any AI API."""
    from . import senses
    root = getattr(getattr(cfg, "senses", None), "models_dir", None)
    if not senses.available(root):
        return None
    try:
        rows = senses.faces(src, start=max(0.0, at - 1.0), dur=2.0, fps=2.0, root=root)
    except Exception:  # noqa: BLE001
        return None
    boxes = [f["box"] for r in rows for f in (r.get("faces") or []) if f.get("box") and len(f["box"]) == 4]
    if not boxes:
        return None
    # Median face box, expanded to typical webcam framing around head & shoulders
    xs = sorted(b[0] + b[2] * 0.5 for b in boxes)
    ys = sorted(b[1] + b[3] * 0.5 for b in boxes)
    ws = sorted(b[2] for b in boxes)
    hs = sorted(b[3] for b in boxes)
    mid = len(boxes) // 2
    cx, cy, fw, fh = xs[mid], ys[mid], ws[mid], hs[mid]
    w = max(0.14, min(0.45, fw * 2.4))
    h = max(0.14, min(0.45, fh * 2.2))
    x = max(0.0, min(1.0 - w, cx - w * 0.5))
    y = max(0.0, min(1.0 - h, cy - h * 0.42))
    return [round(x, 3), round(y, 3), round(w, 3), round(h, 3)]


def find_facecam(cfg, ctx: dict, src: Path, at: float, work: Path, no_ai: bool = False):
    """Find the webcam box in a frame from the middle of the clip. Uses AI vision when available,
    falls back to local MediaPipe face detection, else None (full-height centre crop)."""
    key = ctx.get("key", "")
    cached = _FACECAM_CACHE.get(key)
    if cached and time.time() - cached[1] < 1200 and (no_ai or not cfg.ai.enabled):
        return cached[0]
    box = None
    if not (no_ai or not cfg.ai.enabled):
        frame = work / "facecam.jpg"
        r = subprocess.run(pu.low_priority_cmd([FFMPEG(), "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{at:.2f}",
                            "-i", str(src), "-frames:v", "1", "-vf", "scale=960:-2", "-q:v", "3", str(frame)]),
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, **pu.popen_kwargs())
        if r.returncode == 0 and frame.exists():
            try:
                box = aimod.detect_facecam(cfg, frame)
            except Exception as e:
                logging.getLogger(f"clipper.{key}").warning("facecam detection failed: %s", e)
                if cached and time.time() - cached[1] < 1200:
                    return cached[0]
    if box is None:
        box = _local_facecam(cfg, src, at)
    if box:
        _FACECAM_CACHE[key] = (box, time.time())
    logging.getLogger(f"clipper.{key}").info("facecam: %s", [round(v, 3) for v in box] if box else "none (full crop)")
    return box


class ShutdownInterrupt(Exception):
    """The AI subprocess was terminated because the tool is stopping."""


def make_ctx(cfg, key: str, platform: str, display_name: str, game: str, stream_title: str, url: str,
             spike: dict, handle: str = "", niche: str = "", source_niche: str = "") -> dict:
    """The analysis context. `niche` is the job's explicit niche, `source_niche` the stream's own setting; both empty =
    chosen by stream category, else the configured default (niches.resolve). The resolved id is ctx["niche"]."""
    nid = niches.resolve(cfg, niche, game or "", stream_title or "", source=source_niche)
    return {"key": key, "platform": platform, "display_name": display_name, "handle": handle or display_name,
            "game": game or "", "stream_title": stream_title or "", "url": url, "spike": spike, "niche": nid,
            "seo": srcmod.seo_match(cfg, game or "", stream_title or "", nid)}


def build_timeline(a: float, b: float, sess, det, spike_rel: float) -> list[dict]:
    """5 s rows over the window: chat count/unique/top tokens/samples and audio z. t is relative to window start."""
    step = 5.0
    n = max(1, int((b - a) // step) + (1 if (b - a) % step else 0))
    rows = [{"t": i * step, "count": 0, "users": 0, "tokens": {}, "samples": [], "audio_z": None, "supers": 0}
            for i in range(n)]
    if det is not None and sess is not None:
        for bk in det.buckets_between(sess.wall_pos(a) - 5, sess.wall_pos(b) + 5):
            t = sess.rec_pos((bk["start"] + bk["end"]) / 2) - a
            if not 0 <= t < n * step:
                continue
            r = rows[int(t // step)]
            r["count"] += bk["count"]
            r["users"] += bk["users"]
            r["supers"] += bk["supers"]
            for tok, c in bk["top"]:
                r["tokens"][tok] = r["tokens"].get(tok, 0) + c
            r["samples"] += bk["samples"]
    if sess is not None and getattr(sess, "audio", None) is not None:
        for t, _db, z in sess.audio.series(a, b):
            r = rows[min(n - 1, int((t - a) // step))]
            r["audio_z"] = max(z, r["audio_z"]) if r["audio_z"] is not None else z
    for r in rows:
        r["top"] = sorted(r.pop("tokens").items(), key=lambda kv: -kv[1])[:4]
        r["samples"] = r["samples"][:3]
    return rows


def _clip_words(words, start: float, end: float):
    out = []
    for t, s, e in words:
        if e < start + 0.02 or s > end:
            continue
        out.append((t, max(0.0, s - start), min(end - start, e - start)))
    return out


def analyse_and_render(cfg, store, cid: str, ctx: dict, src, a_off: float, wlen: float, no_ai: bool = False,
                       created_wall: float | None = None) -> dict:
    """Whisper the whole window once, decide the range (AI or heuristic), render, store. Returns the decision."""
    log = logging.getLogger(f"clipper.{ctx['key']}")
    t0 = time.time()
    cdir = cfg.clips_dir / cid
    work = cdir / "work"
    work.mkdir(parents=True, exist_ok=True)
    spike = ctx["spike"]
    words = []
    if cfg.captions.enabled or (cfg.ai.enabled and not no_ai):
        wav = work / "window.wav"
        if extract_wav(src, a_off, wlen, wav):
            words = caps.transcribe(wav, cfg.captions, work, ctx.get("lang", "en"))
    ctx["words"], ctx["window_len"] = words, wlen
    if getattr(getattr(cfg, "senses", None), "enabled", True) and "senses_budget" not in ctx:
        cached = _FACECAM_CACHE.get(ctx.get("key", ""))
        box = cached[0] if cached and time.time() - cached[1] < 1200 else None
        brainmod.analyse_window(cfg, ctx, src, a_off, wlen, words, niches.get(cfg, ctx.get("niche")), facecam=box)
    pre = spike.get("pre_score")
    raw_ai, prompt, ai_error = None, None, None
    decision = None
    if cfg.ai.enabled and not no_ai:
        try:
            sheet = None
            if getattr(cfg.ai, "frames", True):
                sheet = cdir / "frames.jpg"
                try:
                    tf = time.time()
                    anchor = ctx.get("senses_peak")
                    if anchor is None:                       # no senses peak: the chat spike time minus 6 s
                        anchor = max(0.0, float(ctx.get("spike_rel", wlen / 2)) - 6.0)
                    fl = brainmod.make_judge_sheet(src, a_off, wlen, sheet, anchor)
                    ctx["frames"] = list(fl["overview"]) + list(fl["burst"])
                    ctx["frames_layout"] = fl
                    log.info("judge image: %d overview + %d burst frames around t=%s in %.1fs", len(fl["overview"]),
                             len(fl["burst"]), fl.get("anchor"), time.time() - tf)
                except Exception as fe:
                    log.warning("judge image failed: %s", fe)
                    ctx["frames"], ctx["frames_layout"] = [], None
                if not ctx["frames"]:
                    sheet = None
            prompt = aimod.build_prompt(ctx, cfg)
            ta = time.time()
            try:
                raw_ai = aimod.run_claude(cfg, prompt, image=sheet)
            except ValueError as je:  # reply was not valid JSON (e.g. an unescaped quote): ask once more
                log.info("AI reply was not valid JSON, retrying once (%s)", str(je)[:80])
                raw_ai = aimod.run_claude(cfg, prompt + "\n\nIMPORTANT: reply with valid JSON only; escape any double "
                                          "quotes inside strings as \\\" .", image=sheet)
            decision = aimod.validate(raw_ai, ctx, cfg)
            decision["source"] = "ai"
            notify.ai_ok(cfg)
            log.info("AI decision in %.0fs: post=%s score=%s range=%.1f-%.1f (%.0fs) title=%r", time.time() - ta,
                     decision["post"], decision["score"], decision["start"], decision["end"],
                     decision["end"] - decision["start"], decision["title"])
        except Exception as e:
            ai_error = f"{type(e).__name__}: {e}"
            if re.search(r"exited (143|-15|130|-2)\b", str(e)):
                # claude was killed by our own shutdown: don't queue a templated fallback clip
                raise ShutdownInterrupt(ai_error) from e
            log.warning("AI pass failed (%s); using heuristic fallback", ai_error)
            notify.ai_failed(cfg, ai_error)
    if decision is None:
        st, en = aimod.heuristic_range(ctx, cfg)
        title, desc, tags, hashtags = aimod.fallback_text(ctx, cfg)
        hook_line = aimod.fallback_hook(ctx)
        h_score = pre if pre is not None else aimod.heuristic_score(ctx)
        decision = {"post": True, "score": h_score, "start": st, "end": en,
                    "title": title, "hook": hook_line, "premise": "", "description": desc,
                    "tags": tags, "hashtags": hashtags,
                    "reason": "heuristic" + (f" (AI failed: {ai_error[:120]})" if ai_error else
                                             " (No-AI mode)" if not cfg.ai.enabled else " (--no-ai)"),
                    "source": "heuristic"}
    decision["niche"] = ctx.get("niche")
    if "senses" not in decision:            # heuristic fallback: no judge, but keep what the senses heard
        decision["senses"] = brainmod.senses_for_clip(ctx, decision["start"], decision["end"])
        decision["brain"], decision["brain_score"] = None, None
    (cdir / "analysis.json").write_text(json.dumps(
        {"spike": spike, "ctx": {k: v for k, v in ctx.items() if k not in ("words", "spike")},
         "window_len": wlen, "words": words, "prompt": prompt, "ai_raw": raw_ai, "ai_error": ai_error,
         "decision": decision}, indent=1, default=str, ensure_ascii=False), encoding="utf-8")
    start, end = decision["start"], decision["end"]
    dur = end - start
    seo = ctx.get("seo") or {}
    extra = dict(platform=ctx["platform"], stream_key=ctx["key"], display_name=ctx["display_name"], game=ctx["game"],
                 yt_channel=ctx.get("yt_channel", "main"),
                 keyword=seo.get("keyword", ""), score=decision["score"], duration=round(dur, 2),
                 tags_json=json.dumps(decision["tags"]), ai_json=json.dumps(decision, ensure_ascii=False),
                 reason=decision["reason"], event=decision.get("event") or None, theme=decision.get("theme") or None,
                 niche=ctx.get("niche") or None,
                 brain=json.dumps(decision["brain"]) if decision.get("brain") else None,
                 brain_score=decision.get("brain_score"),
                 senses=json.dumps(decision["senses"], ensure_ascii=False) if decision.get("senses") else None)
    if not decision["post"]:
        shutil.rmtree(work, ignore_errors=True)
        store.add_clip(cid, ctx["key"], "", "", decision["title"], decision["description"], spike, status="skipped",
                       created_wall=created_wall, error=decision["reason"][:300], **extra)
        log.info("clip %s SKIPPED (post=false): %s", cid, decision["reason"])
        notify.count("skipped", ctx["key"])
        decision["status"] = "skipped"
        return decision
    layout = pick_layout(cfg, cid, decision.get("meme_caption"), decision.get("headline"), ctx.get("niche"))
    facecam = None
    if layout == "stack":
        facecam = find_facecam(cfg, ctx, Path(src), a_off + start + dur * 0.5, work, no_ai)
    decision["facecam"], decision["layout"] = facecam, layout
    edit = editmod.pick_treatment(cfg, cid, decision)
    decision["edit"] = edit
    extra["ai_json"] = json.dumps(decision, ensure_ascii=False)
    capl = render(Path(src), a_off + start, dur, cdir / "clip.mp4", cdir / "thumb.jpg", work, cfg,
                  _clip_words(words, start, end), hook_text=decision.get("hook", ""), facecam=facecam,
                  layout=layout, meme_lines=decision.get("meme_caption"), premise=decision.get("premise", ""),
                  headline=decision.get("headline"), edit=edit, clip_id=cid,
                  reactions=[{"t": round(r["t"] - start, 2), "text": r["text"]} for r in decision.get("reactions") or []],
                  niche=ctx.get("niche") or "", no_ai=no_ai)
    shutil.rmtree(work, ignore_errors=True)
    status, err = "pending", None
    if decision["score"] < cfg.ai.min_score:
        status, err = "rejected", f"score {decision['score']} < min_score {cfg.ai.min_score}: {decision['reason'][:200]}"
    store.add_clip(cid, ctx["key"], cdir / "clip.mp4", cdir / "thumb.jpg", decision["title"], decision["description"],
                   spike, status=status, created_wall=created_wall, error=err, **extra)
    log.info("CLIP %s %s score=%s %.0fs ready in %.0fs (%d caption chunks, edit=%s%s) -> %s", cid, status.upper(),
             decision["score"], dur, time.time() - t0, len(capl), edit["treatment"],
             " (music wanted, none available)" if edit.get("wanted") else "", cdir / "clip.mp4")
    decision["status"] = status
    decision["path"] = str(cdir / "clip.mp4")
    who = ctx.get("display_name") or ctx["key"]
    decision["star"] = bool(ctx.get("star"))
    decision["yt_channel"] = ctx.get("yt_channel", "main")
    store.set_ai_json(cid, json.dumps(decision, ensure_ascii=False))
    if status == "rejected":
        notify.count("rejected", ctx["key"])
    elif decision.get("source") != "ai":
        notify.count("review", ctx["key"])
        notify.send(cfg, "review", "Clip held for review", f"{who}: {decision['title'][:90]}",
                    subtitle="No AI title (Claude unavailable); not auto-posted")
    else:
        notify.count("ready", ctx["key"])
        if decision.get("banger"):
            notify.count("bangers", ctx["key"])
            notify.send(cfg, "banger", f"🔥 BANGER: {who} (score {decision['score']:g})", decision["title"][:120],
                        subtitle="Open the review page: python -m clipper review")
        elif float(decision["score"]) >= float(getattr(cfg.notify, "min_score", 6)) or \
                (decision.get("star") and float(decision["score"]) >= 6):
            notify.send(cfg, "clip", f"Clip ready: {who} (score {decision['score']:g})", decision["title"][:120],
                        subtitle=f"{dur:.0f}s · {ctx['platform']}")
    return decision


class Cutter(threading.Thread):
    def __init__(self, cfg, store, recorders: dict, stop: threading.Event, detectors: dict | None = None):
        super().__init__(daemon=True, name="cutter")
        self.cfg, self.store, self.recorders, self.stop_evt = cfg, store, recorders, stop
        self.detectors = detectors if detectors is not None else {}
        self.q: queue.Queue = queue.Queue()
        self.busy = 0
        global RENDER_SLOTS
        RENDER_SLOTS = threading.BoundedSemaphore(max(1, int(getattr(cfg.clip, "render_parallel", 2))))
        self._busy_lock = threading.Lock()
        self.log = logging.getLogger("clipper.cutter")

    def submit(self, spike: dict):
        rec = self.recorders.get(spike["channel"])
        sess = rec.session_for(spike["wall_ts"]) if rec else None
        if not sess:
            logging.getLogger(f"clipper.{spike['channel']}").info("spike ignored: stream not being recorded")
            return
        # carry the recorder and detector with the job: the stream may be removed (hot reload) before the cut runs
        self.q.put((spike, sess, rec, self.detectors.get(spike["channel"])))
        notify.count("moments", spike["channel"])

    def run(self):
        # Each job blocks while it waits for context_after seconds of stream to be recorded,
        # so one worker would serialise every stream behind that wait. Run a small pool.
        n = max(1, int(getattr(self.cfg.clip, "workers", 3)))
        extra = [threading.Thread(target=self._work, daemon=True, name=f"cutter-{i}") for i in range(1, n)]
        for t in extra:
            t.start()
        self._work()

    def _work(self):
        while not self.stop_evt.is_set():
            try:
                spike, sess, rec, det = self.q.get(timeout=0.5)
            except queue.Empty:
                continue
            with self._busy_lock:
                self.busy += 1
            try:
                self.process(spike, sess, rec, det)
            except ShutdownInterrupt:
                logging.getLogger(f"clipper.{spike['channel']}").info("moment dropped: AI pass interrupted by shutdown")
            except Exception:
                logging.getLogger(f"clipper.{spike['channel']}").exception("cut failed")
            finally:
                with self._busy_lock:
                    self.busy -= 1

    def _wait_segments(self, sess, b, timeout=150):
        end = time.time() + timeout
        while time.time() < end and not self.stop_evt.is_set():
            segs = sess.segments()
            if segs and segs[-1][2] >= b:
                return segs
            if sess.ended.is_set():
                return sess.segments()
            time.sleep(1)
        return sess.segments()

    def process(self, spike, sess, rec=None, det=None):
        c = self.cfg.clip
        key = spike["channel"]
        log = logging.getLogger(f"clipper.{key}")
        rec = rec or self.recorders[key]
        det = det or self.detectors.get(key)
        # wait for a segment that finished after the spike, so the mapping is anchored on fresh data
        deadline = time.time() + 45
        while not sess.has_anchor_after(spike["wall_ts"]) and time.time() < deadline \
                and not sess.ended.is_set() and not self.stop_evt.is_set():
            time.sleep(1)
        rel = sess.rec_pos(spike["wall_ts"])
        drift = (spike["wall_ts"] - sess.start_wall) - rel
        if abs(drift) > 5:
            log.info("recording is %.0fs behind wall clock (skipped ads); compensated", drift)
        a, b = max(0.0, rel - c.context_before), rel + c.context_after
        segs = self._wait_segments(sess, b, timeout=c.context_after + 120)
        segs = [s for s in segs if s[2] > a and s[1] < b and s[0].exists()]
        if not segs:
            log.warning("no segments cover [%.1f, %.1f], clip dropped", a, b)
            return
        b = min(b, segs[-1][2])
        wlen = b - a
        if wlen < c.min_seconds:
            log.warning("analysis window only %.0fs (< min_seconds), clip dropped", wlen)
            return
        cid = f"{key}-{datetime.fromtimestamp(spike['wall_ts']).strftime('%Y%m%d-%H%M%S')}"
        cdir = self.cfg.clips_dir / cid
        cdir.mkdir(parents=True, exist_ok=True)
        lst = cdir / "concat.txt"
        lst.write_text("".join(f"file '{Path(p).as_posix()}'\n" for p, _, _ in segs), encoding="utf-8")
        cat = cdir / "concat.ts"
        r = subprocess.run([FFMPEG(), "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0",
                            "-i", str(lst), "-c", "copy", str(cat)], capture_output=True, text=True, encoding="utf-8", errors="replace",
                       **pu.popen_kwargs())
        if r.returncode != 0:
            raise RuntimeError(f"concat failed: {r.stderr[-400:]}")
        try:
            spike_rel = rel - a
            az = sess.audio.z_max(rel - 12, rel + 3) if getattr(sess, "audio", None) else None
            if az is not None and spike.get("audio_z") is None:
                spike["audio_z"] = round(az, 2)
            spike["pre_score"] = spk.pre_score(spike, spike.get("audio_z"), self.cfg.detect.audio_boost)
            info = rec.info
            meta = sess.meta
            ctx = make_ctx(self.cfg, key, rec.src.platform,
                           (info.display_name if info else "") or meta.get("display_name") or rec.src.handle,
                           (info.game if info else "") or meta.get("game", ""),
                           (info.title if info else "") or meta.get("stream_title", ""),
                           rec.src.url, spike, rec.src.handle, source_niche=getattr(rec.src, "niche", ""))
            ctx["spike_rel"] = spike_rel
            ctx["lang"] = getattr(rec.src, "lang", "en")
            ctx["star"] = bool(getattr(rec.src, "star", False))
            ctx["yt_channel"] = getattr(rec.src, "yt_channel", "main")
            ctx["timeline"] = build_timeline(a, b, sess, det, spike_rel)
            analyse_and_render(self.cfg, self.store, cid, ctx, cat, a - segs[0][1], wlen,
                               created_wall=spike["wall_ts"])
        finally:
            cat.unlink(missing_ok=True)
            lst.unlink(missing_ok=True)
