"""`python -m clipper doctor`: every check returns Check(level, name, detail, fix). Levels: OK, WARN (the app runs,
something is missing or optional), FAIL (the app cannot do its job). The review page's "Get set up" card reuses
check_ai / check_accounts / check_streams (/api/setup), so nothing here ever makes a paid or network call."""
from __future__ import annotations

import socket
import subprocess
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from . import config as C
from .platform_utils import is_macos, is_windows, popen_kwargs

OK, WARN, FAIL = "OK", "WARN", "FAIL"
MIN_PY = (3, 12)
PORT_MARKER = "Open the link the review command printed"      # what our review server says to a visitor without the key


@dataclass
class Check:
    level: str
    name: str
    detail: str = ""
    fix: str = ""

    def lines(self) -> list[str]:
        head = f"{self.level:<4}  {self.name}" + (f": {self.detail}" if self.detail else "")
        return [head] + ([f"        fix: {self.fix}"] if self.fix and self.level != OK else [])


def _py_fix() -> str:
    if is_windows():
        return "winget install -e --id Python.Python.3.13, then run install.bat again"
    return "brew install python@3.13, then run ./install.sh again"


def _ffmpeg_fix() -> str:
    return "winget install -e --id Gyan.FFmpeg (then open a new terminal)" if is_windows() else "brew install ffmpeg"


def _runs(path: str, *args: str) -> bool:
    """True when `path args` exits 0 (used for ffmpeg -version; split out so tests can mock the binaries)."""
    try:
        r = subprocess.run([path, *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30,
                           **popen_kwargs(low=False))
        return r.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _ffmpeg_filters(ff: str) -> str:
    try:
        return subprocess.run([ff, "-hide_banner", "-filters"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=30, **popen_kwargs(low=False)).stdout or ""
    except (OSError, subprocess.SubprocessError):
        return ""


# ---------------------------------------------------------------------------------------------- individual checks
def check_python() -> Check:
    v = sys.version_info
    name = "python >= 3.12"
    detail = f"{v.major}.{v.minor}.{v.micro} ({sys.executable})"
    if (v.major, v.minor) < MIN_PY:
        return Check(FAIL, name, detail, _py_fix())
    if (v.major, v.minor) < (3, 13):
        return Check(WARN, name, detail + "; the project is tested on 3.13", _py_fix())
    return Check(OK, name, detail)


def check_ffmpeg() -> list[Check]:
    out: list[Check] = []
    ff, fp = C.find_bin("ffmpeg"), C.find_bin("ffprobe")
    ff_ok = bool(ff) and _runs(ff, "-version")
    if not ff:
        out.append(Check(FAIL, "ffmpeg", "not found", _ffmpeg_fix()))
    elif not ff_ok:
        out.append(Check(FAIL, "ffmpeg", f"{ff} does not run", _ffmpeg_fix()))
    else:
        out.append(Check(OK, "ffmpeg", ff))
    if not fp:
        out.append(Check(FAIL, "ffprobe", "not found (it ships with ffmpeg)", _ffmpeg_fix()))
    elif not _runs(fp, "-version"):
        out.append(Check(FAIL, "ffprobe", f"{fp} does not run", _ffmpeg_fix()))
    else:
        out.append(Check(OK, "ffprobe", fp))
    if ff_ok:
        flt = _ffmpeg_filters(ff)
        need = ["overlay", "gblur", "scale", "crop", "split", "eq"]
        miss = [n for n in need if f" {n} " not in flt]
        out.append(Check(FAIL if miss else OK, "ffmpeg filters", ("missing: " + ", ".join(miss)) if miss else "overlay gblur scale crop split eq",
                         "install a full build of ffmpeg: " + _ffmpeg_fix() if miss else ""))
    return out


def check_streamlink() -> Check:
    try:
        import streamlink  # noqa: F401
    except Exception as e:  # noqa: BLE001
        return Check(FAIL, "streamlink", f"not importable ({e.__class__.__name__})", "python -m pip install -r requirements.txt")
    sl = C.find_bin("streamlink")
    if not sl:
        return Check(FAIL, "streamlink", "the python package is installed but its command was not found",
                     "python -m pip install -r requirements.txt")
    return Check(OK, "streamlink", f"{getattr(streamlink, '__version__', '')} {sl}".strip())


def check_packages() -> Check:
    missing = []
    for mod in ("PIL", "numpy", "websockets", "googleapiclient", "google_auth_oauthlib", "google_auth_httplib2", "keyring", "anthropic"):
        try:
            __import__(mod)
        except Exception:  # noqa: BLE001
            missing.append(mod)
    if missing:
        return Check(FAIL, "python packages", "missing: " + ", ".join(missing), "python -m pip install -r requirements.txt")
    return Check(OK, "python packages", "Pillow numpy websockets google-api keyring anthropic")


def check_models(cfg) -> Check:
    from . import brain, senses
    root = brain.root(cfg)
    try:
        import mediapipe  # noqa: F401
    except Exception as e:  # noqa: BLE001
        return Check(WARN, "MediaPipe models", f"mediapipe not importable ({e.__class__.__name__})",
                     "python -m pip install -r requirements.txt")
    st = senses.ensure_models(root, download=False)
    bad = {k: v for k, v in st.items() if v != "ok"}
    if bad:
        return Check(WARN, "MediaPipe models", "not ready: " + ", ".join(f"{k} ({v})" for k, v in bad.items())
                     + "; without them laughter, scream and face signals are skipped", "python -m clipper models")
    return Check(OK, "MediaPipe models", str(root / "models"))


def check_fonts(cfg) -> Check:
    from . import fonts
    roles = ["black", "display", "bold", "italic"]
    found = {r: fonts.resolve(r, str(cfg.captions.font or "") if r == "black" else "") for r in roles}
    miss = [r for r, v in found.items() if not v]
    if miss:
        return Check(WARN, "fonts", "no font found for: " + ", ".join(miss) + " (captions will use Pillow's thin default)",
                     "restore the assets/fonts folder from the download")
    return Check(OK, "fonts", Path(found["black"]).name + " (+ " + ", ".join(Path(found[r]).name for r in roles[1:]) + ")")


def check_encoder(cfg) -> Check:
    from . import platform_utils as pu
    if not C.find_bin("ffmpeg"):
        return Check(WARN, "video encoder", "cannot tell until ffmpeg is installed", _ffmpeg_fix())
    codec = pu.hw_codec(cfg)
    return Check(OK, "video encoder", f"{codec} (clip.encoder = {cfg.clip.encoder}; falls back to libx264 if a render fails)"
                 if codec else f"libx264 software (clip.encoder = {cfg.clip.encoder})")


def check_secrets() -> Check:
    from . import secrets
    try:
        b = secrets.backend()
    except secrets.SecretError as e:
        return Check(FAIL, "secret store", str(e), "set [security] secret_backend = \"auto\" in config.toml")
    if b == "keychain":
        return Check(OK, "secret store", "Windows Credential Manager" if is_windows() else "macOS Keychain" if is_macos() else "OS keychain")
    return Check(OK, "secret store", "restricted files in data/secrets (no OS keychain in use)")


def check_ai(cfg) -> Check:
    """Is an AI backend usable (or No-AI mode enabled)? Looks only at what is stored or installed; never makes a call."""
    from . import ai
    st = ai.status(cfg)
    if not st["enabled"]:
        return Check(OK, "AI backend", "No-AI mode enabled: using local senses, Whisper, and heuristics")
    fix = "Settings > AI: connect a free/OpenAI-compatible provider (Groq, Gemini, Ollama, OpenCode, Custom), paste an Anthropic API key, or install Claude Code"
    if st["backend"] == "api":
        if st["configured"]:
            if st.get("pool_key_count"):
                source = f"{st['pool_key_count']} Anthropic key(s) in the API pool"
            else:
                source = "Anthropic API key from ANTHROPIC_API_KEY" if st["key_from_env"] else "Anthropic API key stored"
            return Check(OK, "AI backend", f"{source}, model {st['api_model']}")
        return Check(FAIL, "AI backend", "ai.backend is \"api\" but no key is stored", fix)
    if st["backend"] == "cli":
        if st["cli_found"]:
            return Check(OK, "AI backend", f"Claude Code CLI {cfg.ai.cli}, model {cfg.ai.model}")
        return Check(FAIL, "AI backend", f"ai.backend is \"cli\" but the Claude Code CLI was not found ({cfg.ai.cli})", fix)
    if st["backend"] in ai.OPENAI_PROVIDERS:
        pinfo = (st.get("providers") or {}).get(st["backend"], {})
        if st["ready"]:
            return Check(OK, "AI backend", f"{pinfo.get('label', st['backend'])}, model {st['model']}")
        return Check(FAIL, "AI backend", f"ai.backend is \"{st['backend']}\" but it is missing a key or base URL", fix)
    return Check(WARN, "AI backend", "not connected yet (clips fall back to a heuristic range and templated text)", fix)


def check_accounts(cfg) -> list[Check]:
    from . import accounts
    try:
        accounts.migrate_if_needed(cfg)
        accts = accounts.list(cfg)
    except Exception as e:  # noqa: BLE001
        return [Check(WARN, "accounts", f"could not read them ({e.__class__.__name__})", "open Settings > Accounts")]
    out = []
    n_ok = 0
    for a in accts:
        st = accounts.state(cfg, a)
        n_ok += st == "connected"
        out.append(Check(OK if st == "connected" else WARN, f"{a['platform']} account {a['id']} ({a.get('name')})",
                         f"{st}, mode {a.get('mode')}", "" if st == "connected" else "Settings > Accounts: connect or reconnect it"))
    if not n_ok:
        out.insert(0, Check(WARN, "accounts", "no account is connected yet (you can still review and export clips)",
                            "Settings > Accounts: connect YouTube or Instagram (docs/SETUP_YOUTUBE.md, docs/SETUP_INSTAGRAM.md)"))
    return out


def check_streams(cfg) -> Check:
    n = len(cfg.streams)
    if not n:
        return Check(WARN, "streams", "none added yet", "Settings > Streams: paste a channel link (or use Past streams)")
    return Check(OK, "streams", f"{n} configured")


def check_port(port: int = 8765) -> Check:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("127.0.0.1", port))
        return Check(OK, f"port {port}", "free")
    except OSError:
        pass
    finally:
        s.close()
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=3).close()
        body = ""
    except urllib.error.HTTPError as e:
        try:
            body = e.read(4096).decode("utf-8", "replace")
        except Exception:  # noqa: BLE001
            body = ""
    except Exception:  # noqa: BLE001
        body = ""
    if PORT_MARKER in body:
        return Check(OK, f"port {port}", "already serving the clipper's review page")
    return Check(WARN, f"port {port}", "in use by another program", f"python -m clipper start --port {port + 1}")


def check_whisper(cfg) -> Check:
    wb = C.find_bin(cfg.captions.whisper_bin)
    if not wb:
        return Check(WARN, "whisper-cli (optional)", "not found: transcript captions and podcast mode are off",
                     "brew install whisper-cpp (macOS) or download whisper.cpp for Windows; the clipper runs without it")
    model_ok = Path(cfg.captions.model).exists()
    return Check(OK if model_ok else WARN, "whisper-cli (optional)", wb + ("" if model_ok else f"; model missing: {cfg.captions.model}"),
                 "" if model_ok else "download ggml-small.en.bin from the whisper.cpp models page into that path")


# ---------------------------------------------------------------------------------------------- runner
def collect(cfg, ci: bool = False, port: int = 8765) -> list[Check]:
    checks: list[Check] = [check_python(), *check_ffmpeg(), check_streamlink(), check_packages(), check_models(cfg),
                           check_fonts(cfg), check_encoder(cfg), check_secrets()]
    if not ci:
        checks.append(check_ai(cfg))
        checks += check_accounts(cfg)
        checks.append(check_streams(cfg))
        checks.append(check_port(port))
    checks.append(check_whisper(cfg))
    return checks


def run(cfg, ci: bool = False, port: int = 8765) -> int:
    checks = collect(cfg, ci, port)
    for c in checks:
        print("\n".join(c.lines()))
    n = {lvl: sum(1 for c in checks if c.level == lvl) for lvl in (OK, WARN, FAIL)}
    print(f"\n{n[OK]} OK, {n[WARN]} WARN, {n[FAIL]} FAIL   (config: {cfg.path})")
    return 1 if n[FAIL] else 0


def setup_status(cfg) -> dict:
    """The three first-run steps for the review page. Local checks only; safe to call on every page load."""
    ai_c = check_ai(cfg)
    accts = check_accounts(cfg)
    connected = [c for c in accts if c.level == OK]
    streams_c = check_streams(cfg)
    steps = [
        {"id": "ai", "title": "Connect the AI", "done": ai_c.level == OK, "detail": ai_c.detail if ai_c.level == OK else
         "Add an Anthropic API key or sign in to Claude Code so Claude can judge and title your clips.", "href": "#settings/ai"},
        {"id": "accounts", "title": "Connect an account", "done": bool(connected), "detail": f"{len(connected)} connected" if connected else
         "Connect YouTube or Instagram to post from here. You can review and export clips without one.", "href": "#settings/accounts"},
        {"id": "streams", "title": "Add a stream", "done": streams_c.level == OK, "detail": streams_c.detail if streams_c.level == OK else
         "Paste a Twitch, YouTube or Kick channel link, or clip a past stream.", "href": "#settings/streams"},
    ]
    done = sum(1 for s in steps if s["done"])
    return {"ok": True, "steps": steps, "done": done, "total": len(steps), "all_done": done == len(steps)}
