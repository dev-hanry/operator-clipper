"""Past-stream (VOD) clipping: paste a link to a finished stream and get clips in the same review queue.

Pipeline per job (one job at a time, downloads and renders at low priority):
  resolve metadata -> download the VOD (or a [start, end] range) with streamlink, chat replay fetched in parallel
  -> find moments (chat spikes via the same Detector run offline, audio loudness peaks, discovery fallback)
  -> cutter.analyse_and_render for the best candidates (same AI editor, layouts, premise, captions, edits).

Public API (used by the watcher, the review server and the CLI):
  submit / list_jobs / cancel / VodWorker / cli.  Jobs live in data/vod_jobs.json (atomic writes + flock, so the
  review server and the watcher can both touch it)."""
from __future__ import annotations

import contextlib
import json
import logging
import math
import os
import re
import shutil
import signal
import statistics
import subprocess
import threading
import time
import uuid
from bisect import bisect_left
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import numpy as np

from . import audio as audiomod
from . import brain as brainmod
from . import niches
from . import sources as srcmod
from . import spikes as spk
from . import vodchat
from .config import Section, find_bin
from .platform_utils import lock_fd, low_priority_cmd, pid_alive, popen_kwargs, replace_file, unlock_fd

log = logging.getLogger("clipper.vod")

RUNNING = ("downloading", "reading_chat", "finding_moments", "rendering")
FINISHED = ("done", "failed", "cancelled")
STATUSES = ("queued",) + RUNNING + FINISHED
PREROLL = 330.0          # chat fetched this long before the range start so the Detector baseline is warm at t=start
MIN_GAP = 90.0           # candidates closer than this are one moment
DISCOVERY_EVERY = 360.0  # discovery windows every ~6 minutes when chat/audio give too few moments
MAX_JOBS_KEPT = 300


class Cancelled(vodchat.Cancelled):
    """The user cancelled the job."""


class Stopped(Cancelled):
    """The process is shutting down (job is requeued, or cancelled in foreground CLI mode)."""


def _opt(cfg, name: str, default):
    """Optional [vod] config value (the section may not exist)."""
    sec = getattr(cfg, "vod", None)
    if sec is None:
        return default
    v = sec.get(name) if isinstance(sec, dict) else getattr(sec, name, None)
    return default if v is None else v


# ---------------------------------------------------------------------------------------------- time helpers
def parse_time(v) -> float | None:
    """'hh:mm:ss', 'mm:ss', '1h2m3s', '90' or a number -> seconds. None / '' -> None."""
    if v is None or (isinstance(v, str) and not v.strip()):
        return None
    if isinstance(v, (int, float)):
        out = float(v)
    else:
        s = str(v).strip().lower()
        m = re.fullmatch(r"(?:(\d+(?:\.\d+)?)h)?\s*(?:(\d+(?:\.\d+)?)m)?\s*(?:(\d+(?:\.\d+)?)s?)?", s)
        if ":" in s:
            parts = s.split(":")
            if len(parts) > 3 or not all(re.fullmatch(r"\d+(?:\.\d+)?", p) for p in parts):
                raise ValueError(f"bad time {v!r} (use hh:mm:ss or seconds)")
            out = 0.0
            for p in parts:
                out = out * 60 + float(p)
        elif m and any(m.groups()):
            h, mi, se = (float(x) if x else 0.0 for x in m.groups())
            out = h * 3600 + mi * 60 + se
        else:
            raise ValueError(f"bad time {v!r} (use hh:mm:ss or seconds)")
    if out < 0 or math.isnan(out):
        raise ValueError(f"time must be positive, got {v!r}")
    return out


def hms(sec: float) -> str:
    sec = int(max(0, sec))
    return f"{sec // 3600}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


def _sl_time(sec: float, ceil: bool = False) -> str:
    sec = int(math.ceil(sec) if ceil else math.floor(sec))
    return f"{sec // 3600:02d}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


# ---------------------------------------------------------------------------------------------- URL validation
KICK_UUID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")


def parse_vod_url(url: str) -> dict:
    """Validate a past-stream link. Returns {platform, vid, channel, url (canonical)}; ValueError otherwise."""
    raw = (url or "").strip()
    if not raw:
        raise ValueError("no link given")
    if not re.match(r"^[a-z]+://", raw, re.I):
        raw = "https://" + raw
    u = urlparse(raw)
    host = re.sub(r"^(www\.|m\.|music\.|gaming\.)", "", (u.hostname or "").lower())
    parts = [p for p in u.path.split("/") if p]
    qs = parse_qs(u.query)
    if host.endswith("twitch.tv"):
        vid = ""
        if len(parts) >= 2 and parts[0] == "videos":
            vid = parts[1]
        elif len(parts) >= 3 and parts[1] in ("v", "video", "videos"):
            vid = parts[2]
        if not re.fullmatch(r"\d{4,}", vid):
            raise ValueError("that is not a Twitch VOD link (expected twitch.tv/videos/<id>); for a live channel "
                             "add it under `streams` in config.toml instead")
        return {"platform": "twitch", "vid": vid, "channel": "", "url": f"https://www.twitch.tv/videos/{vid}"}
    if host.endswith("kick.com"):
        vid = qs.get("video", [""])[0]
        if not vid and len(parts) >= 3 and parts[1] == "videos":
            vid, chan = parts[2], parts[0]
        elif not vid and len(parts) >= 2 and parts[0] in ("video", "videos"):
            vid, chan = parts[1], ""
        else:
            chan = parts[0] if parts and parts[0] not in ("video", "videos") else ""
        if not KICK_UUID.match(vid or ""):
            raise ValueError("that is not a Kick VOD link (expected kick.com/<channel>/videos/<uuid> or "
                             "kick.com/video/<uuid>)")
        return {"platform": "kick", "vid": vid.lower(), "channel": chan.lower(),
                "url": f"https://kick.com/{chan.lower()}/videos/{vid.lower()}" if chan
                else f"https://kick.com/video/{vid.lower()}"}
    if host.endswith("youtube.com") or host == "youtu.be":
        vid = ""
        if host == "youtu.be" and parts:
            vid = parts[0]
        elif parts and parts[0] == "watch":
            vid = qs.get("v", [""])[0]
        elif len(parts) >= 2 and parts[0] in ("live", "embed"):
            vid = parts[1]
        if not re.fullmatch(r"[A-Za-z0-9_-]{11}", vid or ""):
            raise ValueError("that is not a YouTube video link (expected youtube.com/watch?v=<id>, youtu.be/<id> "
                             "or youtube.com/live/<id>)")
        return {"platform": "youtube", "vid": vid, "channel": "", "url": f"https://www.youtube.com/watch?v={vid}"}
    raise ValueError("unsupported link: paste a Twitch VOD (twitch.tv/videos/<id>), a YouTube video or past live, "
                     "or a Kick VOD")


# ---------------------------------------------------------------------------------------------- job store
def _paths(cfg) -> tuple[Path, Path]:
    return cfg.data_dir / "vod_jobs.json", cfg.data_dir / "vod_jobs.lock"


@contextlib.contextmanager
def _txn(cfg, write: bool = True):
    """Locked read (and, if write, atomic rewrite) of the jobs file. flock on a fresh descriptor per call, so it
    serialises threads and processes alike."""
    jf, lf = _paths(cfg)
    jf.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(lf), os.O_RDWR | os.O_CREAT, 0o644)
    try:
        lock_fd(fd, exclusive=write)   # Windows has no shared lock: readers queue there
        jobs: dict = {}
        if jf.exists():
            try:
                jobs = json.loads(jf.read_text(encoding="utf-8") or "{}")
            except ValueError:
                bad = jf.with_name(f"vod_jobs.corrupt-{int(time.time())}.json")
                with contextlib.suppress(OSError):
                    shutil.copy2(jf, bad)
                log.error("vod_jobs.json was corrupt, kept a copy as %s and started a fresh queue", bad.name)
                jobs = {}
        yield jobs
        if write:
            tmp = jf.with_name(f"{jf.name}.tmp{os.getpid()}-{threading.get_ident()}")
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(jobs, f, indent=1, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())
            replace_file(tmp, jf)
    finally:
        os.close(fd)


def _new_id() -> str:
    return f"vod-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4]}"


def _public(j: dict) -> dict:
    return {"id": j["id"], "url": j.get("url", ""), "title": j.get("title", ""), "platform": j.get("platform", ""),
            "streamer": j.get("streamer", ""), "status": j.get("status", "queued"), "stage": j.get("stage", ""),
            "progress": round(float(j.get("progress") or 0.0), 3), "clips_made": int(j.get("clips_made") or 0),
            "clip_ids": list(j.get("clip_ids") or []), "error": j.get("error"), "created": j.get("created"),
            "updated": j.get("updated"),
            # extras the UI may show
            "name": j.get("name"), "lang": j.get("lang"), "niche": j.get("niche") or "", "start": j.get("start"), "end": j.get("end"),
            "max_clips": j.get("max_clips"), "duration": j.get("duration"), "chat": j.get("chat"),
            "cancel_requested": bool(j.get("cancel")), "rejected": j.get("rejected", 0), "skipped": j.get("skipped", 0)}


def _submit(cfg, url, *, name=None, lang=None, start=None, end=None, max_clips=None,
            status="queued", owner=None, niche=None) -> str:
    info = parse_vod_url(url)
    s, e = parse_time(start), parse_time(end)
    if s is not None and e is not None and e <= s:
        raise ValueError(f"end ({hms(e)}) must be after start ({hms(s)})")
    mc = None
    if max_clips not in (None, "", 0):
        try:
            mc = int(max_clips)
        except (TypeError, ValueError):
            raise ValueError(f"max_clips must be a number, got {max_clips!r}") from None
        if not 1 <= mc <= 100:
            raise ValueError("max_clips must be between 1 and 100")
    lg = str(lang).strip().lower() if lang else None
    nz = niches.clean_id(niche)
    if nz and not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,39}", nz):
        raise ValueError("niche must be a pack id like gaming or podcast, or auto")
    now = time.time()
    jid = _new_id()
    rec = {"id": jid, "url": info["url"], "input_url": str(url).strip(), "platform": info["platform"],
           "vid": info["vid"], "name": (str(name).strip() or None) if name else None, "lang": lg,
           "niche": nz or None, "start": s, "end": e, "max_clips": mc, "title": "", "streamer": (str(name).strip() if name else ""),
           "status": status, "stage": "Queued" if status == "queued" else "Starting", "progress": 0.0,
           "clips_made": 0, "clip_ids": [], "error": None, "created": now, "updated": now, "cancel": False,
           "owner_pid": owner, "heartbeat": now}
    with _txn(cfg) as jobs:
        jobs[jid] = rec
        if len(jobs) > MAX_JOBS_KEPT:      # drop the oldest finished jobs
            old = sorted((j for j in jobs.values() if j.get("status") in FINISHED), key=lambda j: j.get("created", 0))
            for j in old[: len(jobs) - MAX_JOBS_KEPT]:
                jobs.pop(j["id"], None)
    return jid


def submit(cfg, url, *, name=None, lang=None, start=None, end=None, max_clips=None, niche=None) -> str:
    """Validate the link and queue a VOD job. start/end: 'hh:mm:ss' or seconds; niche: a niche pack id, or None / 'auto'
    (the source's own setting, then the stream category, then the default niche). Returns the job id."""
    return _submit(cfg, url, name=name, lang=lang, start=start, end=end, max_clips=max_clips, niche=niche)


def list_jobs(cfg) -> list[dict]:
    """All jobs, newest first."""
    with _txn(cfg, write=False) as jobs:
        rows = [_public(j) for j in jobs.values()]
    rows.sort(key=lambda r: r.get("created") or 0, reverse=True)
    return rows


def get_job(cfg, job_id: str) -> dict | None:
    with _txn(cfg, write=False) as jobs:
        j = jobs.get(job_id)
        return _public(j) if j else None


def cancel(cfg, job_id: str) -> bool:
    """Queued jobs are cancelled at once; a running job notices within a few seconds and stops cleanly.
    False when the job does not exist or already finished."""
    with _txn(cfg) as jobs:
        j = jobs.get(job_id)
        if not j or j.get("status") in FINISHED:
            return False
        now = time.time()
        j["cancel"] = True
        j["updated"] = now
        if j.get("status") == "queued":
            j.update(status="cancelled", stage="Cancelled", finished=now)
        else:
            j["stage"] = "Cancelling..."
        return True


def _pid_alive(pid) -> bool:
    return pid_alive(pid)


def recover(cfg) -> int:
    """Jobs left in a running state by a crashed process go back to queued. Returns how many."""
    n = 0
    now = time.time()
    with _txn(cfg) as jobs:
        for j in jobs.values():
            if j.get("status") in RUNNING:
                alive = _pid_alive(j.get("owner_pid")) and j.get("owner_pid") != os.getpid()
                stale = now - float(j.get("heartbeat") or j.get("updated") or 0) > 1800
                if not alive or stale and j.get("owner_pid") != os.getpid():
                    if j.get("cancel"):
                        j.update(status="cancelled", stage="Cancelled", finished=now)
                    else:
                        j.update(status="queued", stage="Re-queued after a crash", progress=0.0, owner_pid=None,
                                 updated=now)
                    n += 1
    if n:
        log.info("re-queued %d VOD job(s) left running by a crash", n)
    return n


def _claim_next(cfg) -> str | None:
    """Atomically take the oldest queued job (only when no other live process is running one)."""
    now = time.time()
    with _txn(cfg) as jobs:
        for j in jobs.values():
            if j.get("status") in RUNNING and _pid_alive(j.get("owner_pid")) and j.get("owner_pid") != os.getpid():
                return None
        queued = sorted((j for j in jobs.values() if j.get("status") == "queued" and not j.get("cancel")),
                        key=lambda j: j.get("created", 0))
        if not queued:
            return None
        j = queued[0]
        j.update(status="downloading", stage="Starting", progress=0.0, owner_pid=os.getpid(), started=now,
                 updated=now, heartbeat=now, error=None)
        return j["id"]


class JobCtl:
    """Progress + cancel plumbing for one running job."""

    def __init__(self, cfg, job_id: str, stop: threading.Event, on_stop: str = "requeue"):
        self.cfg, self.id, self.stop, self.on_stop = cfg, job_id, stop, on_stop
        self._last_chk = 0.0
        self._last_write = 0.0
        self._last_status = None
        self.lock = threading.Lock()

    def check(self):
        if self.stop.is_set():
            raise Stopped("stopping")
        now = time.time()
        if now - self._last_chk < 1.0:
            return
        self._last_chk = now
        with _txn(self.cfg, write=False) as jobs:
            j = jobs.get(self.id)
        if j is None or j.get("cancel"):
            raise Cancelled("cancelled")

    def get(self) -> dict:
        with _txn(self.cfg, write=False) as jobs:
            return dict(jobs[self.id])

    def set(self, force: bool = False, **kw):
        """Write fields; raises Cancelled when the user cancelled (unless force=True, for the final state)."""
        now = time.time()
        with _txn(self.cfg) as jobs:
            j = jobs.get(self.id)
            if j is None:
                raise Cancelled("job removed")
            if j.get("cancel") and not force and j.get("status") not in FINISHED:
                raise Cancelled("cancelled")
            j.update(kw)
            j["updated"] = now
            j["heartbeat"] = now
        self._last_write = now

    def tick(self, status: str, stage: str, progress: float):
        """Throttled progress write (every ~1.5 s, or at once when the status changes)."""
        with self.lock:
            now = time.time()
            if status == self._last_status and now - self._last_write < 1.5:
                return
            self._last_status = status
        self.set(status=status, stage=stage, progress=round(max(0.0, min(1.0, progress)), 3))


# ---------------------------------------------------------------------------------------------- metadata
def _iso_epoch(s) -> float | None:
    if not s:
        return None
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
        return d.timestamp()
    except ValueError:
        return None


def _twitch_meta(info: dict) -> dict:
    q = "query($id:ID!){video(id:$id){title lengthSeconds createdAt game{name} owner{login displayName}}}"
    d = srcmod.http_post_json(vodchat.TWITCH_GQL, {"query": q, "variables": {"id": info["vid"]}},
                              {"Client-ID": vodchat.TWITCH_CLIENT_ID}, timeout=20)
    v = (d.get("data") or {}).get("video")
    if not v:
        raise ValueError("Twitch could not find that video (deleted, expired or private)")
    owner = v.get("owner") or {}
    return {"title": v.get("title") or "", "duration": float(v.get("lengthSeconds") or 0),
            "game": (v.get("game") or {}).get("name") or "", "handle": (owner.get("login") or "").lower(),
            "streamer": owner.get("displayName") or owner.get("login") or "", "air_start": _iso_epoch(v.get("createdAt"))}


def _kick_meta(info: dict) -> dict:
    d = json.loads(srcmod.http_get(f"https://kick.com/api/v1/video/{info['vid']}", {"Accept": "application/json"},
                                   timeout=20))
    if not isinstance(d, dict) or not d.get("livestream"):
        raise ValueError("Kick could not find that video (deleted or private)")
    ls = d["livestream"]
    ch = ls.get("channel") or {}
    cats = ls.get("categories") or []
    dur = float(ls.get("duration") or 0) / 1000.0
    return {"title": ls.get("session_title") or "", "duration": dur,
            "game": (cats[0].get("name") if cats else "") or "", "handle": (ch.get("slug") or info["channel"] or "").lower(),
            "streamer": (ch.get("user") or {}).get("username") or ch.get("slug") or info["channel"],
            "air_start": _iso_epoch(ls.get("start_time")), "channel_id": ls.get("channel_id") or ch.get("id"),
            "source": d.get("source") or ""}


def _youtube_meta(info: dict) -> dict:
    from .ytchat import _find_all
    html = srcmod.http_get(info["url"], srcmod.YT_HEADERS, timeout=25)
    data, player = srcmod.yt_initial(html)
    vd = player.get("videoDetails") or {}
    if not vd:
        ps = (player.get("playabilityStatus") or {}).get("reason") or "no player data"
        raise ValueError(f"YouTube could not load that video ({ps})")
    if vd.get("isLive") or vd.get("isUpcoming"):
        raise ValueError("that YouTube video is live or upcoming: wait until it has ended (or add the channel under "
                         "`streams` to clip it live)")
    mf = (player.get("microformat") or {}).get("playerMicroformatRenderer") or {}
    handle = ""
    m = re.search(r"/@([^/?#]+)", mf.get("ownerProfileUrl") or "")
    if m:
        handle = m.group(1)
    game = ""
    for rm in _find_all(data, "richMetadataRenderer", [])[:1]:
        t = rm.get("title") or {}
        game = t.get("simpleText") or "".join(r.get("text", "") for r in t.get("runs", []))
    lb = mf.get("liveBroadcastDetails") or {}
    return {"title": vd.get("title") or "", "duration": float(vd.get("lengthSeconds") or 0), "game": game,
            "handle": handle or vd.get("channelId", ""), "channel_id": vd.get("channelId", ""),
            "streamer": vd.get("author") or handle, "air_start": _iso_epoch(lb.get("startTimestamp"))}


def resolve_meta(info: dict) -> dict:
    """Platform metadata for a validated link: title, streamer, handle, duration, game, air_start (epoch)."""
    fn = {"twitch": _twitch_meta, "kick": _kick_meta, "youtube": _youtube_meta}[info["platform"]]
    last = None
    for i in range(3):
        try:
            m = fn(info)
            break
        except ValueError:
            raise
        except Exception as e:  # noqa: BLE001 (network)
            last = e
            time.sleep(1.5 * (i + 1))
    else:
        raise RuntimeError(f"could not read video metadata: {last}")
    m.update(platform=info["platform"], vid=info["vid"], url=info["url"])
    m.setdefault("channel_id", None)
    return m


def channel_url(meta: dict) -> str:
    p, h = meta["platform"], meta.get("handle") or ""
    if p == "twitch":
        return f"https://www.twitch.tv/{h}"
    if p == "kick":
        return f"https://kick.com/{h}"
    if h and not re.fullmatch(r"UC[\w-]{20,}", h):
        return f"https://www.youtube.com/@{h}"
    return f"https://www.youtube.com/channel/{meta.get('channel_id') or h}"


def configured_source(cfg, meta: dict):
    """A sources.Source for the VOD's channel, carrying lang / detect overrides / star / display name when the
    channel is one of the configured streams."""
    cands = [channel_url(meta)]
    if meta["platform"] == "youtube" and meta.get("channel_id"):
        cands.append(f"https://www.youtube.com/channel/{meta['channel_id']}")
    first = None
    for u in cands:
        try:
            src = srcmod.with_stream_opts(cfg, srcmod.parse_source(u, cfg.names))
        except ValueError:
            continue
        first = first or src
        if src.detect_overrides or src.lang != "en" or src.star or src.name_hint or src.niche:
            return src
    return first


def moment_url(meta: dict, off: float) -> str:
    t = int(max(0, off))
    if meta["platform"] == "twitch":
        return f"{meta['url']}?t={t // 3600}h{t % 3600 // 60}m{t % 60}s"
    if meta["platform"] == "youtube":
        return f"{meta['url']}&t={t}s"
    return meta["url"]


# ---------------------------------------------------------------------------------------------- download
def _probe_value(path, entry: str) -> float | None:
    try:
        r = subprocess.run([find_bin("ffprobe") or "ffprobe", "-v", "error", "-show_entries", entry, "-of",
                            "default=nw=1:nk=1", str(path)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15, **popen_kwargs(low=False))
        return float(r.stdout.strip().splitlines()[0])
    except (subprocess.TimeoutExpired, OSError, ValueError, IndexError):
        return None


def _probe_duration(path) -> float | None:
    return _probe_value(path, "format=duration")


def _probe_start(path) -> float | None:
    return _probe_value(path, "format=start_time")


def _tail(path: Path, n: int = 600) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")[-n:].strip()
    except OSError:
        return ""


def _run(cmd: list[str], ctl: JobCtl, log_path: Path, out: Path | None = None, expected: float | None = None,
         on_progress=None, timeout: float | None = None) -> int:
    """Run a download command at low priority, polling for cancel; reports seconds downloaded (ffprobe of the
    growing file). Returns the exit code."""
    with open(log_path, "ab") as lf:
        proc = subprocess.Popen(low_priority_cmd(cmd), stdout=lf, stderr=lf, stdin=subprocess.DEVNULL, **popen_kwargs())
        t0 = time.time()
        last_probe = 0.0
        try:
            while proc.poll() is None:
                time.sleep(0.7)
                ctl.check()
                now = time.time()
                if timeout and now - t0 > timeout:
                    raise RuntimeError(f"download timed out after {timeout:.0f}s")
                if out is not None and on_progress and now - last_probe >= 4.0 and out.exists():
                    last_probe = now
                    d = _probe_duration(out)
                    if d:
                        on_progress(d)
        except BaseException:
            proc.terminate()
            try:
                proc.wait(timeout=6)
            except subprocess.TimeoutExpired:
                proc.kill()
            raise
    return proc.returncode


def _streamlink_bin() -> str:
    sl = find_bin("streamlink")
    if not sl:
        raise RuntimeError("streamlink not found (run the installer again: ./install.sh on macOS, install.bat on Windows)")
    return sl


def _youtube_stream_kind(url: str) -> tuple[str, dict]:
    """('hls', {}) when streamlink offers HLS for this video, else ('http', {url, headers}) for the best progressive
    stream (YouTube serves finished videos as 360p progressive MP4 to streamlink)."""
    r = subprocess.run([_streamlink_bin(), "--json", url], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90, **popen_kwargs(low=False))
    data = json.loads(r.stdout or "{}")
    streams = data.get("streams") or {}
    if not streams:
        raise RuntimeError(f"streamlink found no stream: {data.get('error', 'unknown error')[:200]}")
    if any(str(v.get("type", "")).startswith("hls") for v in streams.values()):
        return "hls", {}
    best = streams.get("best") or next(iter(streams.values()))
    return "http", {"url": best.get("url"), "headers": best.get("headers") or {}}


def download(cfg, ctl: JobCtl, meta: dict, start: float, end: float, workdir: Path, progress) -> dict:
    """Download [start, end] of the VOD into workdir/vod.ts. Returns {file, dl_start, dl_dur, how}.
    progress(seconds_done, expected_seconds)."""
    quality = str(_opt(cfg, "quality", "720p60,720p,best"))
    out = workdir / "vod.ts"
    logf = workdir / "download.log"
    span = end - start
    ffmpeg = find_bin("ffmpeg") or "ffmpeg"
    sl = None
    kind = "hls"
    http = {}
    # target + streamlink url per platform
    if meta["platform"] == "twitch":
        target = meta["url"]
    elif meta["platform"] == "kick":
        target = f"hls://{meta['source']}" if meta.get("source") else f"https://kick.com/{meta['handle']}/videos/{meta['vid']}"
    else:
        kind, http = _youtube_stream_kind(meta["url"])
        target = meta["url"]
    if kind == "hls":
        sl = _streamlink_bin()

    def sl_cmd(o: Path, s: float | None, dur: float | None) -> list[str]:
        cmd = [sl, "-f", "--stream-segment-threads", "3", "--retry-open", "3"]
        if s and s > 0:
            cmd += ["--hls-start-offset", _sl_time(s)]
        if dur:
            cmd += ["--stream-segmented-duration", _sl_time(dur, ceil=True)]
        return cmd + ["-o", str(o), target, quality]

    def prog(expected):
        return lambda d: progress(min(d, expected), expected)

    def good(p: Path, want: float) -> bool:
        d = _probe_duration(p) if p.exists() else None
        return bool(d) and d >= max(10.0, 0.6 * want)

    how = "streamlink range"
    dl_start = start
    if kind == "http":
        how = "ffmpeg range (YouTube progressive 360p)"
        hdr = "".join(f"{k}: {v}\r\n" for k, v in (http.get("headers") or {}).items())
        cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y"]
        if hdr:
            cmd += ["-headers", hdr]
        cmd += ["-ss", f"{start:.2f}", "-i", http["url"], "-t", f"{span:.2f}", "-c", "copy", "-f", "mpegts", str(out)]
        rc = _run(cmd, ctl, logf, out, span, prog(span), timeout=_opt(cfg, "download_timeout", 4 * 3600))
        if rc != 0 or not good(out, span):
            raise RuntimeError(f"YouTube download failed: {_tail(logf)}")
        return {"file": out, "dl_start": start, "dl_dur": _probe_duration(out) or span, "how": how}
    # streamlink HLS (Twitch, Kick, YouTube past lives that expose HLS)
    start_flag = start if start > 0 else None
    rc = _run(sl_cmd(out, start_flag, span if (start > 0 or span) else None), ctl, logf, out, span, prog(span),
              timeout=_opt(cfg, "download_timeout", 4 * 3600))
    if rc != 0 or not good(out, span):
        # fallback: download from the start up to `end`, then trim [start, end] with ffmpeg
        how = "full download + trim (range options failed)"
        log.warning("range download failed (%s); falling back to download from 0 + trim", _tail(logf, 200))
        full = workdir / "full.ts"
        rc = _run(sl_cmd(full, None, end), ctl, logf, full, end, prog(end), timeout=_opt(cfg, "download_timeout", 4 * 3600))
        if rc != 0 or not full.exists():
            raise RuntimeError(f"streamlink failed: {_tail(logf)}")
        r = subprocess.run(low_priority_cmd([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{start:.2f}",
                            "-i", str(full), "-t", f"{span:.2f}", "-c", "copy", str(out)]), capture_output=True,
                           text=True, encoding="utf-8", errors="replace", **popen_kwargs())
        full.unlink(missing_ok=True)
        if r.returncode != 0 or not out.exists():
            raise RuntimeError(f"trim failed: {r.stderr[-300:]}")
        return {"file": out, "dl_start": start, "dl_dur": _probe_duration(out) or span, "how": how}
    # where did the range really start? streamlink begins at the first segment boundary at/after `start`, and the file
    # keeps the stream's own timestamps, so calibrate the timestamp base with a one-segment download from offset 0
    if start > 0:
        file_start = _probe_start(out)
        cal = workdir / "cal.ts"
        try:
            rc = _run([sl, "-f", "--stream-segmented-duration", "1", "-o", str(cal), target, quality], ctl, logf,
                      timeout=120)
            base = _probe_start(cal) if rc == 0 and cal.exists() else None
        finally:
            cal.unlink(missing_ok=True)
        if file_start is not None and base is not None:
            cand = file_start - base
            if start - 1.0 <= cand <= start + 20.0:
                dl_start = max(0.0, cand)
            else:
                log.warning("timestamp calibration off (%.1fs vs requested %.1fs); using the requested start", cand, start)
    return {"file": out, "dl_start": dl_start, "dl_dur": _probe_duration(out) or span, "how": how}


# ---------------------------------------------------------------------------------------------- audio
def loudness(path, check=lambda: None, progress=lambda f: None, total: float = 0.0) -> list[tuple[float, float]]:
    """[(t_center_seconds_in_file, rms_dB)] per second, streamed through ffmpeg (low memory for multi-hour files)."""
    sr = audiomod.SR
    cmd = [find_bin("ffmpeg") or "ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(path),
           "-vn", "-ac", "1", "-ar", str(sr), "-f", "s16le", "pipe:1"]
    proc = subprocess.Popen(low_priority_cmd(cmd), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, **popen_kwargs())
    out: list[tuple[float, float]] = []
    buf = b""
    sec = 0
    last = 0.0
    try:
        while True:
            data = proc.stdout.read(sr * 2 * 30)
            if not data:
                break
            buf += data
            n = len(buf) // (sr * 2)
            if n:
                pcm = np.frombuffer(buf[: n * sr * 2], dtype=np.int16).astype(np.float64) / 32768.0
                pcm = pcm.reshape(n, sr)
                rms = np.sqrt(np.mean(pcm * pcm, axis=1))
                db = np.maximum(-90.0, 20 * np.log10(rms + 1e-9))
                for i in range(n):
                    out.append((sec + i + 0.5, float(db[i])))
                sec += n
                buf = buf[n * sr * 2:]
            now = time.time()
            if now - last > 2:
                last = now
                check()
                if total:
                    progress(min(1.0, sec / total))
    except BaseException:
        proc.kill()
        raise
    finally:
        proc.stdout.close()
        proc.wait()
    return out


def audio_z(points: list[tuple[float, float]]) -> list[tuple[float, float, float]]:
    """(t, dB, z) with the same robust rolling baseline the live AudioMonitor uses (median / MAD of the last 300 s)."""
    base: deque = deque(maxlen=audiomod.BASELINE_SECONDS)
    out = []
    for t, db in points:
        if len(base) < audiomod.MIN_BASELINE:
            z = 0.0
        else:
            vals = list(base)
            med = statistics.median(vals)
            mad = statistics.median(abs(v - med) for v in vals) * 1.4826
            z = (db - med) / max(mad, 1.5)
        out.append((t, db, float(z)))
        base.append(db)
    return out


def audio_peaks(zs: list[tuple[float, float, float]], sigma: float) -> list[tuple[float, float]]:
    """Sustained loud audio (z >= sigma for SUSTAIN_SECONDS in a row): [(t_file, peak_z)], one per streak."""
    out: list[list[float]] = []
    streak, cur = 0, None
    for t, _db, z in zs:
        if z >= sigma:
            streak += 1
            if cur is not None:
                cur[1] = max(cur[1], z)
            if streak >= audiomod.SUSTAIN_SECONDS and cur is None:
                cur = [t, z]
                out.append(cur)
        else:
            streak, cur = 0, None
    return [(a, b) for a, b in out]


def _zmax(zs, zt, a: float, b: float) -> float:
    i, j = bisect_left(zt, a), bisect_left(zt, b)
    return max((zs[k][2] for k in range(i, j)), default=0.0)


# ---------------------------------------------------------------------------------------------- moment detection
def detect_chat_spikes(msgs: list, dcfg, key: str, t_hi: float) -> tuple[list[dict], list[dict]]:
    """Run spikes.Detector offline over a chat replay [(offset_s, user, text)], using the message offsets as the
    clock (it buckets by ts // bucket_seconds, so synthetic timestamps work). Returns (spikes, buckets); spike
    wall_ts is the bucket end in VOD seconds."""
    spikes: list[dict] = []
    buckets: list[dict] = []
    if not msgs:
        return spikes, buckets
    d = dcfg.as_dict()
    bsec = float(d.get("bucket_seconds", 5))
    # the live floors were measured on complete live chat; a replay can be thinner (e.g. YouTube top chat), so cap
    # the floor at a multiple of this replay's own typical bucket
    span = max(bsec, msgs[-1][0] - msgs[0][0])
    per_bucket = len(msgs) * bsec / span
    floor = float(d.get("min_messages", 10))
    d["min_messages"] = max(3.0, min(floor, max(4.0, 3.0 * per_bucket)))
    det = spk.Detector(key, Section(d), on_spike=spikes.append, on_bucket=lambda i: buckets.append({
        "start": i["bucket_end"] - bsec, "end": i["bucket_end"], "count": i["count"], "users": i["users"],
        "top": i["top"][:6], "samples": i["samples"], "supers": i["supers"]}), chat_enabled=True)
    for t, u, x in msgs:
        det.feed(t, u, x)
    det.tick(max(t_hi, msgs[-1][0]) + 2 * bsec)
    for s in spikes:
        s["vod_offset"] = s["wall_ts"]
        s["effective_min_messages"] = d["min_messages"]
    return spikes, buckets


def _spike_base(key: str, off: float, source: str, hook: str, audio_z=None) -> dict:
    return {"channel": key, "wall_ts": off, "source": source, "count": 0, "users": 0, "unique_ratio": 0.0,
            "baseline_mean": 0.0, "chat_z": 0.0, "top_tokens": [], "samples": [], "superchats": 0, "hook": hook,
            "mix": {}, "audio_z": None if audio_z is None else round(audio_z, 2)}


def _curve_max(curve, a: float, b: float) -> float:
    """Highest attention curve value in file seconds [a, b] (the curve is on a 1 s grid from 0)."""
    if not curve:
        return 0.0
    i, j = max(0, int(a)), min(len(curve) - 1, int(b))
    return max((curve[k]["v"] for k in range(i, j + 1)), default=0.0)


def build_candidates(chat_spikes: list[dict], peaks: list[tuple[float, float]], zs, msgs: list, *, key: str,
                     dl_start: float, dl_end: float, dcfg, max_clips: int, pool: int | None = None,
                     min_gap: float = MIN_GAP, discovery_every: float = DISCOVERY_EVERY, curve: list[dict] | None = None,
                     senses_peaks: list[dict] | None = None, transcript: list[dict] | None = None,
                     transcript_gap: float = 40.0) -> list[dict]:
    """Merge chat spikes, audio-only peaks, attention (senses) peaks, transcript segments and (if too few) discovery
    windows into a ranked, gap-separated list of candidates [{offset, source, pre_score, spike}] (offset = VOD seconds;
    transcript candidates also carry "window" = (a, b) in FILE seconds: the segment plus 10 s padding).
    zs/peaks/curve/senses_peaks/transcript are in file time. A chat or audio candidate that sits on an attention peak
    gets a bonus (the curve value); a transcript segment that contains a senses peak gets +1."""
    pool = pool or max_clips * 2
    boost = float(getattr(dcfg, "audio_boost", 1.5))
    zt = [p[0] for p in zs]
    lo, hi = dl_start, dl_end
    cands: list[dict] = []
    for s in chat_spikes:
        off = float(s["wall_ts"])
        if not (lo + 3.0 <= off <= hi):
            continue
        f = off - dl_start
        az = _zmax(zs, zt, f - 12, f + 3) if zs else None
        s = dict(s)
        if az is not None:
            s["audio_z"] = round(az, 2)
        s["pre_score"] = spk.pre_score(s, s.get("audio_z"), boost)
        if curve:
            s["senses_v"] = round(_curve_max(curve, f - 12, f + 3), 3)
            s["pre_score"] = round(min(10.0, s["pre_score"] + 1.5 * s["senses_v"]), 1)
        cands.append({"offset": off, "source": "chat", "pre_score": s["pre_score"], "spike": s})
    mt = [m[0] for m in msgs]
    for tf, pz in peaks:
        off = dl_start + tf
        if not (lo + 3.0 <= off <= hi):
            continue
        # chat counts as alive when it was talking around the loud moment; then the chat detector owns that spot
        near = bisect_left(mt, off + 15) - bisect_left(mt, off - 60)
        if near >= 10:
            continue
        sp = _spike_base(key, off, "audio", spk.DEFAULT_HOOK, pz)
        sp["pre_score"] = spk.pre_score(sp, pz, boost)
        if curve:
            sp["senses_v"] = round(_curve_max(curve, tf - 12, tf + 3), 3)
            sp["pre_score"] = round(min(10.0, sp["pre_score"] + 1.5 * sp["senses_v"]), 1)
        cands.append({"offset": off, "source": "audio", "pre_score": sp["pre_score"], "spike": sp})
    covered = [(float(sg["start"]) - brainmod.PAD_S, float(sg["end"]) + brainmod.PAD_S) for sg in transcript or []]
    for p in senses_peaks or []:
        off = dl_start + float(p["t"])
        if not (lo + 3.0 <= off <= hi) or any(a <= float(p["t"]) <= b for a, b in covered):
            continue                       # a peak inside a transcript segment's window is part of that candidate
        sp = _spike_base(key, off, "senses", "attention peak", None)
        sp["why"] = list(p.get("why") or [])
        sp["senses_v"] = round(float(p["v"]), 3)
        sp["pre_score"] = round(min(10.0, 2.0 + 7.0 * float(p["v"])), 1)
        cands.append({"offset": off, "source": "senses", "pre_score": sp["pre_score"], "spike": sp})
    for sg in transcript or []:
        s0, e0 = float(sg["start"]), float(sg["end"])
        off = dl_start + s0
        if not (lo <= off <= hi):
            continue
        has_peak = any(s0 <= float(p["t"]) <= e0 for p in senses_peaks or [])
        sp = _spike_base(key, off, "transcript", sg.get("hook") or "story", None)
        sp["segment"] = {"start": round(dl_start + s0, 1), "end": round(dl_start + e0, 1), "hook": sg.get("hook", ""),
                         "why": sg.get("why", ""), "score": sg.get("score"), "senses_peak_inside": has_peak}
        sp["pre_score"] = round(min(10.0, float(sg.get("score", 5)) + (1.0 if has_peak else 0.0)), 1)
        cands.append({"offset": off, "source": "transcript", "pre_score": sp["pre_score"], "spike": sp, "gap": transcript_gap,
                      "window": (max(0.0, s0 - brainmod.PAD_S), min(dl_end - dl_start, e0 + brainmod.PAD_S))})
    cands = rank(cands, pool, min_gap)
    if len(cands) < max_clips and hi - lo > 60:
        want = pool - len(cands)
        grid = []
        t = lo + discovery_every / 2
        while t <= hi - 20 and len(grid) < 2000:
            grid.append(t)
            t += discovery_every
        grid = [g for g in grid if all(abs(g - c["offset"]) >= min_gap for c in cands)]
        if len(grid) > want:
            step = len(grid) / want
            grid = [grid[int(i * step)] for i in range(want)]
        for g in grid:
            f = g - dl_start
            az = _zmax(zs, zt, f - 12, f + 3) if zs else None
            sp = _spike_base(key, g, "discovery", "first look", az)
            sp["pre_score"] = spk.pre_score(sp, sp.get("audio_z"), boost)
            cands.append({"offset": g, "source": "discovery", "pre_score": sp["pre_score"], "spike": sp})
        cands = rank(cands, pool, min_gap)
    return cands


def rank(cands: list[dict], n: int, min_gap: float = MIN_GAP) -> list[dict]:
    """Best pre-score first; a candidate within min_gap seconds of a better one is dropped (a candidate may carry its own
    smaller "gap", e.g. transcript segments, which are whole stories); keep the top n."""
    order = {"chat": 0, "transcript": 1, "senses": 2, "audio": 3, "discovery": 4}
    kept: list[dict] = []
    for c in sorted(cands, key=lambda c: (-c["pre_score"], order.get(c["source"], 5), c["offset"])):
        if all(abs(c["offset"] - k["offset"]) >= min(min_gap, c.get("gap", min_gap), k.get("gap", min_gap)) for k in kept):
            kept.append(c)
            if len(kept) >= n:
                break
    return kept


def build_rows(a: float, b: float, dl_start: float, buckets: list[dict], zs, zt, step: float = 5.0) -> list[dict]:
    """The same 5 s timeline rows the live cutter gives the AI (t relative to window start, a/b in file seconds)."""
    n = max(1, int((b - a) // step) + (1 if (b - a) % step else 0))
    rows = [{"t": i * step, "count": 0, "users": 0, "tokens": {}, "samples": [], "audio_z": None, "supers": 0}
            for i in range(n)]
    for bk in buckets:
        t = (bk["start"] + bk["end"]) / 2 - dl_start - a
        if not 0 <= t < n * step:
            continue
        r = rows[int(t // step)]
        r["count"] += bk["count"]
        r["users"] += bk["users"]
        r["supers"] += bk["supers"]
        for tok, c in bk["top"]:
            r["tokens"][tok] = r["tokens"].get(tok, 0) + c
        r["samples"] += bk["samples"]
    i, j = bisect_left(zt, a), bisect_left(zt, b)
    for k in range(i, j):
        t, _db, z = zs[k]
        r = rows[min(n - 1, int((t - a) // step))]
        r["audio_z"] = max(z, r["audio_z"]) if r["audio_z"] is not None else z
    for r in rows:
        r["top"] = sorted(r.pop("tokens").items(), key=lambda kv: -kv[1])[:4]
        r["samples"] = r["samples"][:3]
    return rows


# ---------------------------------------------------------------------------------------------- the attention brain
def _brain_scan(cfg, ctl: JobCtl, job: dict, pack, vod_path: Path, dl_start: float, dl_dur: float, key: str, lang: str,
                zs, buckets: list[dict], workdir: Path) -> dict:
    """Optional whole-file passes: transcript scan (pack [detect] transcript_scan = true: whisper once, then Claude over the
    text) and the senses scan (vod_budget). Returns {"kw": build_candidates kwargs, "info": timings}. Never raises (a failed
    pass only means fewer candidate sources); cancellation and shutdown still propagate."""
    kw: dict = {}
    info: dict = {"vod_budget": brainmod.budget(cfg, "vod"), "transcript_scan": bool(pack.transcript_scan)}
    words: list = []
    if pack.transcript_scan and cfg.ai.enabled:
        try:
            t0 = time.time()
            ctl.tick("finding_moments", "Transcribing the audio for the transcript scan", 0.45)
            words = brainmod.transcribe_full(cfg, vod_path, dl_dur, workdir, lang)
            info["transcribe_seconds"] = round(time.time() - t0, 1)
            info["words"] = len(words)
            ctl.check()
            if words:
                t1 = time.time()
                segs = brainmod.transcript_scan(
                    cfg, pack, words, dl_dur, lang, check=ctl.check,
                    progress=lambda f: ctl.tick("finding_moments", f"Reading the transcript {int(f * 100)}%", 0.45 + 0.03 * f))
                kw["transcript"] = segs
                info["transcript_seconds"] = round(time.time() - t1, 1)
                info["transcript_segments"] = len(segs)
            else:
                log.warning("%s: transcript scan skipped: no transcript (whisper unavailable or no speech)", job["id"])
        except Cancelled:
            raise
        except Exception as e:  # noqa: BLE001
            if "exited 143" in str(e) or "exited -15" in str(e):
                raise Stopped(str(e)) from e
            log.warning("%s: transcript scan failed: %s", job["id"], e)
    bud = brainmod.budget(cfg, "vod")
    if bud != "off":
        try:
            t0 = time.time()
            crop = None
            if pack.layout_default == "stack":
                from . import cutter
                try:
                    box = cutter.find_facecam(cfg, {"key": key}, vod_path, dl_dur * 0.5, workdir)
                    crop = brainmod._crop_px(vod_path, box) if box else None
                except Exception as e:  # noqa: BLE001
                    log.warning("%s: facecam for the senses scan failed: %s", job["id"], e)
            chat_pts = []
            for bk in buckets:
                mid = (bk["start"] + bk["end"]) / 2 - dl_start
                for k in range(5):
                    chat_pts.append({"t": mid - 2.5 + k + 0.5, "v": bk["count"] / 5.0})
            loud_pts = [{"t": t, "v": z} for t, _db, z in zs]
            ctl.tick("finding_moments", "Watching and listening (attention scan)", 0.48)
            res = brainmod.scan_video(
                cfg, vod_path, dl_dur, bud, pack.sense_weights, chat_pts, loud_pts, words or None, crop,
                tick=lambda f: ctl.tick("finding_moments", f"Attention scan {int(f * 100)}%", 0.48 + 0.04 * f), check=ctl.check)
            n_want = max(6, int(job.get("max_clips") or 0) * 3)
            kw["curve"] = res["curve"]
            kw["senses_peaks"] = res["peaks"][:n_want]
            info.update(senses_seconds=round(time.time() - t0, 1), senses_timing=res["timing"], senses_reason=res["reason"],
                        attention_peaks=len(kw["senses_peaks"]), facecam_crop=crop)
            log.info("%s: attention scan of %.0fs in %.0fs %s%s", job["id"], dl_dur, time.time() - t0, res["timing"],
                     f" ({res['reason']})" if res["reason"] else "")
        except Cancelled:
            raise
        except Exception as e:  # noqa: BLE001
            log.warning("%s: attention scan failed: %s", job["id"], e)
    return {"kw": kw, "info": info}


# ---------------------------------------------------------------------------------------------- the job
def _clip_id(key: str, stamp_wall: float, off: float) -> str:
    return f"{key}-{datetime.fromtimestamp(stamp_wall).strftime('%Y%m%d-%H%M%S')}-{int(off)}"


def _pipeline(cfg, store, ctl: JobCtl, job: dict, workdir: Path) -> dict:
    from . import cutter
    t_job = time.time()
    info = parse_vod_url(job["url"])
    ctl.tick("downloading", "Looking up the video", 0.01)
    meta = resolve_meta(info)
    dur_total = float(meta.get("duration") or 0.0)
    start = float(job.get("start") or 0.0)
    end = float(job["end"]) if job.get("end") else dur_total
    if dur_total and end > dur_total:
        end = dur_total
    if not end:
        raise RuntimeError("could not tell how long the video is: give --end")
    if end - start < 30:
        raise ValueError(f"range {hms(start)} to {hms(end)} is shorter than 30 seconds (video is {hms(dur_total)})")
    span = end - start
    src = configured_source(cfg, meta)
    display = job.get("name") or srcmod.derive_display_name(src, meta.get("streamer") or "")
    lang = (job.get("lang") or (src.lang if src else "en") or "en").lower()
    handle = srcmod._safe(meta.get("handle") or meta.get("streamer") or "unknown")
    key = f"vod-{meta['platform']}-{handle}"
    dcfg = srcmod.detect_cfg(cfg, src) if src else cfg.detect
    max_clips = int(job.get("max_clips") or max(3, min(20, round(span / 600))))
    ctl.set(title=meta["title"], streamer=display, duration=dur_total, game=meta.get("game"),
            stage=f"{display}: {hms(start)} to {hms(end)} of {hms(dur_total)}")
    log.info("%s: %s | %s | %s | game=%r | range %s-%s | max %d clips", job["id"], meta["platform"], display,
             meta["title"][:60], meta.get("game"), hms(start), hms(end), max_clips)

    # disk space guard (720p60 is roughly 0.9 MB/s)
    rate = 0.25e6 if meta["platform"] == "youtube" else 0.95e6
    free = shutil.disk_usage(cfg.data_dir).free
    if span * rate * 1.15 > free:
        raise RuntimeError(f"not enough free disk space: ~{span * rate / 1e9:.1f} GB needed, {free / 1e9:.1f} GB free "
                           "(use --start/--end to clip a shorter range)")

    st = {"dl": 0.0, "dl_text": "", "chat": 0.0, "chat_done": False}
    abort_chat = threading.Event()

    def publish(status="downloading"):
        extra = "" if st["chat_done"] else f" | chat replay {int(st['chat'] * 100)}%"
        ctl.tick(status, (st["dl_text"] or "Downloading") + extra, 0.02 + 0.38 * st["dl"])

    def dl_progress(done, expected):
        st["dl"] = done / max(expected, 1.0)
        st["dl_text"] = f"Downloading video {hms(done)} of {hms(expected)}"
        publish()

    # --- chat replay (parallel with the download) -------------------------------------------------
    chat = {"msgs": None, "error": None}
    chat_lo = max(0.0, start - PREROLL)

    def chat_check():
        if abort_chat.is_set():
            raise vodchat.Cancelled("chat fetch aborted")
        ctl.check()

    def chat_prog(f):
        st["chat"] = f
        if st["dl"] >= 0.999:
            ctl.tick("reading_chat", f"Reading chat replay {int(f * 100)}%", 0.4)

    def chat_worker():
        try:
            chat["msgs"] = vodchat.fetch(meta, chat_lo, end, chat_check, chat_prog)
        except vodchat.ChatUnavailable as e:
            chat["error"] = str(e)
        except vodchat.Cancelled:
            chat["error"] = "aborted"
        except Exception as e:  # noqa: BLE001
            chat["error"] = f"{type(e).__name__}: {e}"
            log.warning("chat replay failed: %s", e)
        finally:
            st["chat_done"] = True

    chat_thread = threading.Thread(target=chat_worker, daemon=True, name="vod-chat")
    chat_thread.start()

    # --- download ----------------------------------------------------------------------------------
    t0 = time.time()
    dl = download(cfg, ctl, meta, start, end, workdir, dl_progress)
    vod_path: Path = dl["file"]
    dl_start, dl_dur = float(dl["dl_start"]), float(dl["dl_dur"])
    dl_end = dl_start + dl_dur
    log.info("%s: downloaded %s (%s) in %.0fs; file starts at VOD %s, %s long", job["id"], vod_path.name, dl["how"],
             time.time() - t0, hms(dl_start), hms(dl_dur))
    st["dl"] = 1.0
    deadline = time.time() + float(_opt(cfg, "chat_timeout", 1800))
    while chat_thread.is_alive():
        ctl.tick("reading_chat", f"Reading chat replay {int(st['chat'] * 100)}%", 0.4)
        if time.time() > deadline:
            abort_chat.set()
            chat["error"] = "chat replay timed out"
        chat_thread.join(timeout=1.0)
        ctl.check()
    msgs = chat["msgs"]
    if msgs:
        vodchat.save(msgs, workdir / "chat.jsonl")
        chat_note = f"{len(msgs)} messages"
    else:
        chat_note = f"unavailable ({chat['error'] or 'no messages in range'})"
        msgs = []
    log.info("%s: chat replay: %s", job["id"], chat_note)
    ctl.set(chat=chat_note)

    # --- find moments -----------------------------------------------------------------------------
    ctl.tick("finding_moments", "Measuring audio loudness", 0.41)
    pts = loudness(vod_path, ctl.check, lambda f: ctl.tick("finding_moments", f"Measuring audio loudness {int(f * 100)}%",
                                                           0.41 + 0.04 * f), dl_dur)
    zs = audio_z(pts)
    zt = [p[0] for p in zs]
    ctl.tick("finding_moments", "Finding moments", 0.45)
    chat_spikes, buckets = detect_chat_spikes(msgs, dcfg, key, end) if msgs else ([], [])
    peaks = audio_peaks(zs, float(dcfg.audio_sigma)) if getattr(dcfg, "audio", True) else []
    pool = max_clips * 2
    pack = niches.get(cfg, niches.resolve(cfg, job.get("niche") or "", meta.get("game") or "", meta["title"],
                                          source=getattr(src, "niche", "") if src else ""))
    brain_extra = _brain_scan(cfg, ctl, job, pack, vod_path, dl_start, dl_dur, key, lang, zs, buckets, workdir)
    cands = build_candidates(chat_spikes, peaks, zs, msgs, key=key, dl_start=dl_start, dl_end=dl_end, dcfg=dcfg,
                             max_clips=max_clips, pool=pool, **brain_extra["kw"])
    n_by = {s: sum(1 for c in cands if c["source"] == s) for s in ("chat", "audio", "senses", "transcript", "discovery")}
    log.info("%s: %d chat spikes, %d audio peaks, %d attention peaks, %d transcript segments -> %d candidates %s",
             job["id"], len(chat_spikes), len(peaks), len(brain_extra["kw"].get("senses_peaks") or []),
             len(brain_extra["kw"].get("transcript") or []), len(cands), n_by)
    (workdir / "candidates.json").write_text(json.dumps(
        [{k: c[k] for k in ("offset", "source", "pre_score")} | {"at": hms(c["offset"])} for c in cands], indent=1))
    ctl.set(stage=f"{len(cands)} candidate moments ({n_by['chat']} chat, {n_by['audio']} audio, {n_by['senses']} attention, "
                  f"{n_by['transcript']} transcript, {n_by['discovery']} discovery); chat: {chat_note}")

    # --- render ---------------------------------------------------------------------------------------
    c = cfg.clip
    made: list[str] = []
    rejected = skipped = errors = 0
    results: list[dict] = []
    stamp_base = meta.get("air_start") or float(job.get("created") or time.time())
    for n, cand in enumerate(cands, 1):
        if len(made) >= max_clips:
            break
        ctl.check()
        off = cand["offset"]
        f = off - dl_start
        if cand.get("window"):                       # transcript segment: the segment plus padding
            a, b = cand["window"]
        else:
            a, b = max(0.0, f - c.context_before), min(dl_dur, f + c.context_after)
        wlen = b - a
        if wlen < c.min_seconds:
            continue
        spike = dict(cand["spike"])
        wall = stamp_base + off
        spike["wall_ts"] = wall
        spike.update(vod=True, vod_job=job["id"], vod_offset=round(off, 1), chat_replay=bool(msgs))
        cid = _clip_id(key, wall, off)
        ctl.tick("rendering", f"Moment {n}/{len(cands)} at {hms(off)} ({cand['source']}, {len(made)}/{max_clips} clips)",
                 0.52 + 0.47 * (len(made) / max_clips))
        ctx = cutter.make_ctx(cfg, key, meta["platform"], display, meta.get("game") or "", meta["title"],
                              moment_url(meta, off - 12), spike, handle, niche=job.get("niche") or "",
                              source_niche=getattr(src, "niche", "") if src else "")
        ctx["spike_rel"] = f - a
        ctx["lang"] = lang
        ctx["star"] = bool(getattr(src, "star", False)) if src else False
        ctx["yt_channel"] = getattr(src, "yt_channel", "main") if src else "main"
        ctx["timeline"] = build_rows(a, b, dl_start, buckets, zs, zt)
        ctx["vod"] = {"job": job["id"], "offset": round(off, 1), "source_url": meta["url"]}
        seg = spike.get("segment")
        if seg:
            ctx["scan_hint"] = (f'The transcript scan suggested the segment t={seg["start"] - dl_start - a:.0f} to t={seg["end"] - dl_start - a:.0f} '
                                f'("{str(seg.get("hook") or "")[:100]}"): {str(seg.get("why") or "")[:200]} It can be wrong; judge the '
                                f'frames and the transcript yourself.')
        try:
            dec = cutter.analyse_and_render(cfg, store, cid, ctx, vod_path, a, wlen)
        except cutter.ShutdownInterrupt as e:
            raise Stopped(str(e)) from e
        except vodchat.Cancelled:
            raise
        except Exception:
            errors += 1
            log.exception("%s: moment at %s failed", job["id"], hms(off))
            continue
        try:
            store.mark_vod(cid, job["id"])
        except Exception:
            log.exception("could not tag %s as a VOD clip", cid)
        st_ = dec.get("status")
        results.append({"id": cid, "offset": off, "status": st_, "score": dec.get("score"), "title": dec.get("title"),
                        "premise": dec.get("premise"), "source": cand["source"], "path": dec.get("path"),
                        "brain_score": dec.get("brain_score"), "brain": dec.get("brain"),
                        "senses": dec.get("senses"), "senses_timing": ctx.get("senses_timing")})
        if st_ == "pending":
            made.append(cid)
            ctl.set(clips_made=len(made), clip_ids=list(made))
        elif st_ == "rejected":
            rejected += 1
        else:
            skipped += 1
        ctl.set(rejected=rejected, skipped=skipped)
    summary = {"job": job["id"], "url": meta["url"], "title": meta["title"], "streamer": display, "game": meta.get("game"),
               "range": [start, end], "download": dl["how"], "chat": chat_note, "candidates": n_by,
               "brain_scan": brain_extra["info"], "clips_made": len(made), "rejected": rejected, "skipped": skipped, "errors": errors,
               "results": results, "seconds": round(time.time() - t_job)}
    return summary


def run_job(cfg, store, job_id: str, stop: threading.Event | None = None, on_stop: str = "requeue") -> dict:
    """Run one claimed job to the end (any exception is recorded on the job). Returns the final public job dict."""
    stop = stop or threading.Event()
    ctl = JobCtl(cfg, job_id, stop, on_stop)
    workdir = cfg.data_dir / "vods" / job_id
    shutil.rmtree(workdir, ignore_errors=True)
    workdir.mkdir(parents=True, exist_ok=True)
    summary: dict = {}
    try:
        job = ctl.get()
        summary = _pipeline(cfg, store, ctl, job, workdir)
        n = summary["clips_made"]
        ctl.set(force=True, status="done", progress=1.0, finished=time.time(), error=None,
                stage=f"Done: {n} clip{'s' if n != 1 else ''} in the review queue"
                      + (f" ({summary['rejected']} low score kept as rejected)" if summary["rejected"] else ""))
    except Stopped:
        if on_stop == "cancel":
            ctl.set(force=True, status="cancelled", stage="Cancelled", finished=time.time())
        else:
            ctl.set(force=True, status="queued", stage="Interrupted, will resume", progress=0.0, owner_pid=None)
            log.info("%s: interrupted by shutdown, back in the queue", job_id)
    except vodchat.Cancelled:
        ctl.set(force=True, status="cancelled", stage="Cancelled", finished=time.time())
        log.info("%s: cancelled", job_id)
    except Exception as e:  # noqa: BLE001
        log.exception("%s: failed", job_id)
        with contextlib.suppress(Exception):
            ctl.set(force=True, status="failed", stage="Failed", error=f"{type(e).__name__}: {e}"[:500],
                    finished=time.time())
    finally:
        keep = bool(_opt(cfg, "keep_video", False))
        for name in ("cal.ts", "full.ts") + (() if keep else ("vod.ts",)):
            (workdir / name).unlink(missing_ok=True)
        try:
            j = get_job(cfg, job_id) or {}
            (workdir / "job.json").write_text(json.dumps({"job": j, "summary": summary}, indent=1, default=str,
                                                         ensure_ascii=False), encoding="utf-8")
        except Exception:  # noqa: BLE001
            log.exception("could not write job.json")
    return get_job(cfg, job_id) or {}


class VodWorker(threading.Thread):
    """Runs queued VOD jobs one at a time inside the watcher process. Survives errors per job; jobs left running by
    a crash are re-queued on start."""

    def __init__(self, cfg, store, stop: threading.Event):
        super().__init__(daemon=True, name="vod-worker")
        self.cfg, self.store, self.stop_evt = cfg, store, stop
        self.current: str | None = None

    def run(self):
        try:
            recover(self.cfg)
        except Exception:  # noqa: BLE001
            log.exception("vod recovery failed")
        while not self.stop_evt.is_set():
            try:
                jid = _claim_next(self.cfg)
            except Exception:  # noqa: BLE001
                log.exception("vod queue read failed")
                self.stop_evt.wait(5)
                continue
            if not jid:
                self.stop_evt.wait(3)
                continue
            self.current = jid
            try:
                run_job(self.cfg, self.store, jid, self.stop_evt)
            except Exception:  # noqa: BLE001
                log.exception("vod job %s crashed", jid)
            finally:
                self.current = None


# ---------------------------------------------------------------------------------------------- CLI
def _fmt_job(j: dict) -> str:
    when = datetime.fromtimestamp(j["created"]).strftime("%m-%d %H:%M") if j.get("created") else ""
    title = (j.get("title") or j["url"])[:48]
    err = f"  ERROR {j['error'][:80]}" if j.get("error") else ""
    return (f"{j['id']}  {j['status']:<15} {int((j.get('progress') or 0) * 100):3d}%  {when}  "
            f"{j.get('streamer') or j['platform']}: {title}  clips={j['clips_made']}{err}")


def cli(cfg, args) -> int:
    """`python -m clipper vod ...`: args has url, name, lang, start, end, max_clips, now, list, cancel."""
    g = lambda k, d=None: getattr(args, k, d)  # noqa: E731
    if g("list"):
        jobs = list_jobs(cfg)
        if not jobs:
            print("no VOD jobs yet")
        for j in jobs:
            print(_fmt_job(j))
            if j["status"] in RUNNING:
                print(f"      {j['stage']}")
        return 0
    if g("cancel"):
        ok = cancel(cfg, g("cancel"))
        print(f"cancel requested for {g('cancel')}" if ok else f"{g('cancel')}: not found or already finished")
        return 0 if ok else 1
    if not g("url"):
        print("give a link to a finished stream (Twitch VOD, YouTube video / past live, Kick VOD), or --list / --cancel ID")
        return 2
    kw = dict(name=g("name"), lang=g("lang"), start=g("start"), end=g("end"), max_clips=g("max_clips"),
              niche=g("niche"))
    if not g("now"):
        jid = submit(cfg, g("url"), **kw)
        print(f"queued {jid}\nthe watcher (python -m clipper watch) runs it; add --now to run it in the foreground; "
              f"check with: python -m clipper vod --list")
        return 0
    from .store import Store
    with contextlib.suppress(Exception):
        os.nice(10)         # foreground jobs also run at low priority so live recording is never starved
    store = Store(cfg.db_path)
    jid = _submit(cfg, g("url"), status="downloading", owner=os.getpid(), **kw)
    stop = threading.Event()
    old = signal.signal(signal.SIGINT, lambda *_: stop.set())
    print(f"running {jid} in the foreground (Ctrl+C cancels)")
    done = threading.Event()

    def printer():
        last = None
        while not done.wait(2):
            j = get_job(cfg, jid)
            if not j:
                return
            line = f"[{int(j['progress'] * 100):3d}%] {j['status']}: {j['stage']}"
            if line != last:
                print(line, flush=True)
                last = line
    threading.Thread(target=printer, daemon=True).start()
    try:
        j = run_job(cfg, store, jid, stop, on_stop="cancel")
    finally:
        done.set()
        signal.signal(signal.SIGINT, old)
    print(f"\n{_fmt_job(j)}\n{j.get('stage', '')}")
    for cid in j.get("clip_ids", []):
        print(f"  clip {cid}: {cfg.clips_dir / cid / 'clip.mp4'}")
    return 0 if j.get("status") == "done" else 1
