"""TOML config loading (stdlib tomllib) with defaults, plus binary lookup helpers."""
from __future__ import annotations

import copy
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

from .platform_utils import popen_kwargs, replace_file

ROOT = Path(__file__).resolve().parent.parent
HOMEBREW_BIN = "/opt/homebrew/bin"       # kept for old imports; see extra_bin_dirs()

DEFAULTS: dict = {
    "streams": [],
    "names": {},
    "record": {"quality": "1080p60,1080p,720p60,best", "low_latency": True,
               "segment_seconds": 10, "keep_hours": 2},
    "chat": {  # Kick moved from Pusher to Centrifugo; the realtime endpoint tells us which. Legacy keys are the last resort.
        "kick_realtime_url": "https://web.kick.com/api/v1/realtime/channels/{channel_id}/chat/connection",
        "kick_auth_url": "https://web.kick.com/api/v1/realtime/auth/connection",
        "kick_pusher_keys": ["32cbd69e4b950bf97679", "eb1d5f283081a78b932c"],
        "kick_pusher_cluster": "us2",
    },
    "detect": {"bucket_seconds": 5, "baseline_buckets": 60, "warmup_buckets": 12,
               "min_messages": 10, "sigma": 3.0, "ratio": 2.5, "per_user_cap": 2,
               "discovery_minutes": 12,      # calm stream in a [[seo.games]] game: sample a first-look window this often (0 = off)
               "cooldown_seconds": 90, "min_unique_ratio": 0.5,
               "audio": True, "audio_sigma": 3.5, "audio_boost": 1.5,
               "ignore_users": ["nightbot", "streamelements", "moobot", "fossabot", "wizebot",
                                "streamlabs", "soundalerts", "sery_bot"]},
    "clip": {"min_seconds": 8, "max_seconds": 90, "context_before": 75, "context_after": 45,
             "layout": "stack", "fg_zoom": 1.0, "workers": 3, "hook": True, "hook_font_size": 66,
             "layouts": {"stack": 50, "headline": 50}, "meme_captions": False,
             "premise": True, "watermark": "",
             "encoder": "auto", "video_bitrate": "8M", "render_parallel": 2},
    "captions": {"enabled": True, "whisper_bin": "whisper-cli",
                 "model": "~/.cache/hyperframes/whisper/models/ggml-small.en.bin",
                 # used for any stream with lang != "en"; translate = English captions from Hindi etc.
                 "model_multilingual": "~/.cache/hyperframes/whisper/models/ggml-small.bin",
                 "translate": True,
                 "words_per_chunk": 3,
                 "font": "",                 # "" = the bundled heavy font (assets/fonts); or a path to any .ttf / .otf
                 "font_size": 92, "mode": "reactions"},
    "ai": {"enabled": True, "cli": "~/.local/bin/claude", "model": "sonnet",
           "backend": "auto",            # auto | cli | api | groq | gemini | ollama | opencode | custom
           "allow_provider_fallback": False,  # cross-provider failover requires explicit opt-in
           "api_model": "claude-opus-5-5",
           "openai_model": "",
           "openai_vision_model": "",
           "provider_models": "",         # remembered model per service (JSON), see ai.provider_models
           "ollama_url": "http://localhost:11434/v1",
           "custom_url": "",
           "timeout_seconds": 120, "min_score": 4, "playbook_file": "playbook.md",
           "launch_mode": True,          # new game: first looks (places, cars, apps, mechanics) count as postable
           "frames": True,               # send a frame contact sheet so the AI can SEE the moment
           "frame_every_seconds": 10},
    # seo.games: optional hand-written keyword entries (match / keyword / hashtags / tags / aliases); they win over the
    # [seo] section of the niche packs, which carry the built-in ones.
    "seo": {"games": []},
    # niche packs (niches/<id>/pack.toml): default = the niche used when a stream or job does not pick one and the
    # category does not match a pack; user_dir = extra pack folder (empty = data/niches), its packs override built-in ones
    "niche": {"default": "gaming", "user_dir": ""},
    # attention brain, stage 1 (clipper/senses.py): local sound, face, motion and speech signals for every candidate
    "senses": {"enabled": True, "window_budget": "full", "vod_budget": "full", "live_sound": True,
               "live_sound_every": 10, "faces_fps": 2.0, "models_dir": "models"},
    # burned-in text watermark applied at post time per account (clipper/watermark.py); the master clip.mp4 stays clean
    "watermark": {"enabled": False, "text": "", "youtube_text": "", "instagram_text": "", "style": "drift", "opacity": 0.25, "size": "medium"},
    "audio": {"enabled": True, "loudnorm": True, "sfx_dir": "assets/sfx", "music_dir": "assets/music", "music_db": -14,
              "emotional_events": ["ending", "chapter1_end", "beat_game", "death", "goodbye", "sad"],
              "experiment_share": 0.3, "experiments": {"sfx_hits": 1, "punch_zoom": 1, "sfx_and_zoom": 1},
              "force_treatment": ""},
    "instagram": {"enabled": True, "token_file": "instagram_token.txt", "token_store": "data/instagram_token.json",
                  "api_version": "v27.0", "autopost": False, "max_posts_per_day": 4, "min_minutes_between_posts": 120,
                  "max_minutes_between_posts": 240, "quiet_hours": "02:00-08:00", "quiet_tz": "America/New_York",
                  "min_score_autopost": 7, "per_streamer_daily_cap": 2, "max_age_hours": 18, "share_to_feed": True},
    "notify": {"enabled": True,
               # clip = clip ready (score >= min_score), review = clip held (no AI title), uploaded, upload_failed,
               # ai = Claude down / back, login = YouTube login about to expire, hourly = summary,
               # run = clipper started / stopped, live = streamer went live (off by default: noisy with 31 streams)
               "events": ["run", "banger", "clip", "review", "uploaded", "upload_failed", "ai", "login", "hourly", "trends_updated", "trends_failed"],
               "min_score": 6, "sound": "Glass", "sound_events": ["banger", "uploaded", "upload_failed", "ai", "login"]},
    "youtube": {"autopost": False, "privacy": "public", "max_uploads_per_day": 12,
                "min_minutes_between_posts": 20, "max_minutes_between_posts": 55,
                "quiet_hours": "03:00-07:00", "quiet_tz": "America/New_York",
                "ramp_start": "", "ramp_caps": [5, 8, 12],
                "autopost_heuristic": False, "login_expiry_days": 7, "banger_boost": 1.3, "star_boost": 1.2,
                "min_score_autopost": 7, "per_streamer_daily_cap": 4,
                "freshness_half_life_hours": 3, "max_age_hours": 24,
                "title_template": "{kw_prefix}{streamer} {hook}",
                "description_template": "{streamer} {hook} in {game_phrase}.\n{kw} clips from {streamer}'s live stream.\n\n{hashtags}",
                "tags": [],                   # optional extra tags for keyword streams; the niche pack's own [seo] tags are used otherwise
                "category_id": "20", "default_language": "en", "client_secret": "client_secret.json",
                "token": "data/youtube_token.json",
                # extra channels: [[youtube.channels]] name, title, token, langs (e.g. an Indian channel for lang "hi")
                "channels": []},
    "security": {"keyring_service": "operator-clipper", "secret_backend": "auto"},   # auto | keychain | file
    "trends": {"enabled": True, "run_at": "08:00", "mode": "auto", "lookback_days": 7, "top_n": 30,
               "max_watchlist": 80,
               "search_queries": ["gta 6", "gta 6 funny", "gta 6 streamer"],
               "api_daily_budget": 3000, "planner": "ai", "max_queries": 16,
               "discover_min_views": 50000, "api_key_file": "youtube_api_key.txt",
               "own_channel_id": "",
               "topic_keywords": ["gta 6", "gta6", "gta vi", "gtavi", "gta 6's", "#gta6", "grand theft auto"]},
}


class Section:
    """Dict wrapper with attribute access."""

    def __init__(self, d: dict):
        self.__dict__.update(d)

    def as_dict(self) -> dict:
        return dict(self.__dict__)

    def __repr__(self):
        return f"Section({self.__dict__})"


class Config:
    def __init__(self, raw: dict, path: Path | None, streams_override: bool = False):
        self.path = path
        self.streams_override = streams_override   # True when data/streams.json is in charge of the stream list
        # each entry is a URL string or an inline table:
        #   { url = "...", name = "CarryMinati", lang = "hi", min_messages = 40 }
        streams, self.stream_opts = [], {}
        self.names: dict[str, str] = dict(raw.get("names", {}))
        for e in raw.get("streams", []):
            if isinstance(e, dict):
                u = str(e.get("url", "")).strip()
                if not u:
                    continue
                opts = {k: v for k, v in e.items() if k != "url"}
                if opts.get("name"):
                    self.names[u] = str(opts["name"])
                self.stream_opts[u] = opts
            else:
                u = str(e).strip()
            if u:
                streams.append(u)
        for c in ([] if streams_override else raw.get("channels", [])):  # backward compatibility: old twitch login list
            u = f"https://www.twitch.tv/{str(c).lower().lstrip('#')}"
            if u not in streams:
                streams.append(u)
        # no streams yet is a valid state: add them in the review page, Settings > Streams (or in config.toml)
        self.streams: list[str] = streams
        self.record = Section(raw["record"])
        self.chat = Section(raw["chat"])
        self.detect = Section(raw["detect"])
        self.clip = Section(raw["clip"])
        self.captions = Section(raw["captions"])
        self.ai = Section(raw["ai"])
        self.seo = Section(raw["seo"])
        self.niche = Section(raw["niche"])
        self.senses = Section(raw["senses"])
        self.watermark = Section(raw["watermark"])
        self.youtube = Section(raw["youtube"])
        self.notify = Section(raw["notify"])
        self.audio = Section(raw["audio"])
        self.instagram = Section(raw["instagram"])
        self.trends = Section(raw["trends"])
        self.security = Section(raw["security"])
        self.root = ROOT
        self.data_dir = data_dir()
        self.cli_overrides: dict = {}   # e.g. {"youtube": {"autopost": True}} from --autopost; survives reload
        self.captions.model = str(Path(os.path.expanduser(self.captions.model)))
        self.captions.model_multilingual = str(Path(os.path.expanduser(self.captions.model_multilingual)))
        self.ai.cli = resolve_ai_cli(self.ai.cli)
        self.clip.max_seconds = min(float(self.clip.max_seconds), 180.0)
        self.clip.min_seconds = min(float(self.clip.min_seconds), self.clip.max_seconds)
        self.youtube.client_secret = self._abs(self.youtube.client_secret)
        self.youtube.token = self._abs(self.youtube.token)
        chans = []
        for c in list(getattr(self.youtube, "channels", []) or []):
            if not isinstance(c, dict) or not c.get("name"):
                continue
            chans.append({"name": str(c["name"]), "title": str(c.get("title", c["name"])),
                          "token": self._abs(str(c.get("token", f"data/youtube_token_{c['name']}.json"))),
                          "langs": [str(x).lower() for x in c.get("langs", [])]})
        if not any(c["name"] == "main" for c in chans):
            chans.insert(0, {"name": "main", "title": "Main channel", "token": self.youtube.token, "langs": []})
        self.yt_channels = chans

    @property
    def channels(self) -> list[str]:
        """Legacy accessor: the configured stream URLs."""
        return self.streams

    def _abs(self, p: str) -> str:
        pp = Path(os.path.expanduser(p))
        return str(pp if pp.is_absolute() else ROOT / pp)

    @property
    def ai_tmp_dir(self) -> Path: return self.data_dir / "ai_tmp"
    @property
    def sessions_dir(self) -> Path: return self.data_dir / "sessions"
    @property
    def clips_dir(self) -> Path: return self.data_dir / "clips"
    @property
    def chat_dir(self) -> Path: return self.data_dir / "chat"
    @property
    def logs_dir(self) -> Path: return self.data_dir / "logs"
    @property
    def db_path(self) -> Path: return self.data_dir / "clips.sqlite"

    def ensure_dirs(self):
        for d in (self.sessions_dir, self.clips_dir, self.chat_dir, self.logs_dir, self.ai_tmp_dir):
            d.mkdir(parents=True, exist_ok=True)


def _merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


# ---------------------------------------------------------------------------------------------------------------
# Override files written by the control panel (review page), never by hand-edited config:
#   data/streams.json   the stream list (replaces config.toml `streams` once it exists)
#   data/settings.json  nested overrides merged over config.toml (dicts merge, lists replace)
# CLIPPER_DATA_DIR points the whole data folder somewhere else (tests); default is <project>/data.
log = logging.getLogger("clipper.config")
SECTIONS = ("record", "chat", "detect", "clip", "captions", "ai", "seo", "niche", "senses", "watermark", "youtube", "notify", "audio", "instagram", "trends", "security")
STREAMS_FILE, SETTINGS_FILE = "streams.json", "settings.json"
KNOWN_PLATFORMS = ("twitch", "youtube", "kick")


def data_dir() -> Path:
    env = os.environ.get("CLIPPER_DATA_DIR")
    return Path(env).expanduser().resolve() if env else ROOT / "data"


def streams_path() -> Path:
    return data_dir() / STREAMS_FILE


def settings_path() -> Path:
    return data_dir() / SETTINGS_FILE


def write_json_atomic(path: Path, obj) -> None:
    """Write JSON next to the target, fsync, then rename over it: readers never see a half-written file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(obj, f, indent=2, ensure_ascii=False)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        replace_file(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def write_text_atomic(path: Path, text: str) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        replace_file(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _read_override(path: Path, kind: type, strict: bool = False):
    """Parsed JSON of the right kind, or None when the file is missing (or, unless strict, unusable)."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as e:
        if strict:
            raise ValueError(f"{Path(path).name} is not valid JSON ({e})") from e
        log.warning("ignoring %s: %s", Path(path).name, e)
        return None
    if not isinstance(data, kind):
        if strict:
            raise ValueError(f"{Path(path).name} must contain a JSON {kind.__name__}")
        log.warning("ignoring %s: expected a JSON %s", Path(path).name, kind.__name__)
        return None
    return data


def _mtime_ns(p: Path) -> int:
    try:
        return p.stat().st_mtime_ns
    except OSError:
        return 0


def override_stamp() -> tuple[int, int]:
    """(streams.json mtime, settings.json mtime); 0 = file absent. Cheap change detector for long-running processes."""
    return _mtime_ns(streams_path()), _mtime_ns(settings_path())


# ------------------------------------------------------------------ settings schema (what the panel may write)
LAYOUT_KEYS = ("stack", "headline", "meme")
SETTINGS_SCHEMA: dict[str, dict] = {
    "youtube.autopost": {"t": "bool"},
    "youtube.max_uploads_per_day": {"t": "int", "min": 1, "max": 100},
    "youtube.min_score_autopost": {"t": "num", "min": 0, "max": 10},
    "instagram.autopost": {"t": "bool"},
    "instagram.max_posts_per_day": {"t": "int", "min": 1, "max": 50},
    "instagram.min_score_autopost": {"t": "num", "min": 0, "max": 10},
    "instagram.min_minutes_between_posts": {"t": "int", "min": 0, "max": 1440},
    "instagram.max_minutes_between_posts": {"t": "int", "min": 0, "max": 2880},
    "clip.layouts": {"t": "layouts"},
    "clip.premise": {"t": "bool"},
    "clip.watermark": {"t": "str", "maxlen": 40},
    "clip.min_seconds": {"t": "num", "min": 3, "max": 60},
    "clip.max_seconds": {"t": "num", "min": 10, "max": 180},
    "captions.mode": {"t": "enum", "values": ("reactions", "transcript")},
    "audio.enabled": {"t": "bool"},
    "audio.loudnorm": {"t": "bool"},
    "audio.experiment_share": {"t": "num", "min": 0, "max": 0.5},
    "audio.music_db": {"t": "num", "min": -40, "max": 0},
    "ai.enabled": {"t": "bool"},
    "ai.backend": {"t": "enum", "values": ("auto", "cli", "api", "groq", "gemini", "ollama", "opencode", "custom")},
    "ai.allow_provider_fallback": {"t": "bool"},
    "ai.api_model": {"t": "str", "maxlen": 60},
    "ai.openai_model": {"t": "str", "maxlen": 160},
    "ai.openai_vision_model": {"t": "str", "maxlen": 160},
    "ai.provider_models": {"t": "str", "maxlen": 4000},
    "ai.ollama_url": {"t": "str", "maxlen": 300},
    "ai.custom_url": {"t": "str", "maxlen": 300},
    "ai.frames": {"t": "bool"},
    "ai.launch_mode": {"t": "bool"},
    "ai.min_score": {"t": "num", "min": 0, "max": 10},
    "trends.enabled": {"t": "bool"},
    "trends.mode": {"t": "enum", "values": ("auto", "review")},
    "trends.run_at": {"t": "hhmm"},
    "trends.lookback_days": {"t": "int", "min": 1, "max": 30},
    "trends.api_daily_budget": {"t": "int", "min": 200, "max": 9500},
    "trends.planner": {"t": "enum", "values": ("ai", "seeds")},
    "trends.max_queries": {"t": "int", "min": 4, "max": 30},
    "niche.default": {"t": "niche"},
    "senses.enabled": {"t": "bool"},
    "senses.window_budget": {"t": "enum", "values": ("full", "audio", "off")},
    "senses.vod_budget": {"t": "enum", "values": ("full", "audio", "off")},
    "senses.live_sound": {"t": "bool"},
    "senses.live_sound_every": {"t": "int", "min": 5, "max": 120},
    "senses.faces_fps": {"t": "num", "min": 0.5, "max": 4},
    "watermark.enabled": {"t": "bool"},
    "watermark.text": {"t": "str", "maxlen": 40},
    "watermark.youtube_text": {"t": "str", "maxlen": 40},
    "watermark.instagram_text": {"t": "str", "maxlen": 40},
    "watermark.style": {"t": "enum", "values": ("drift", "center", "low")},
    "watermark.opacity": {"t": "num", "min": 0.1, "max": 0.6},
    "watermark.size": {"t": "enum", "values": ("small", "medium", "large")},
}
# Paths that only take effect after the clipper restarts (none of the panel settings do: the watcher reloads them).
RESTART_PATHS: set[str] = set()


def _check_value(path: str, spec: dict, v):
    t = spec["t"]
    if t == "bool":
        if not isinstance(v, bool):
            raise ValueError(f"{path} must be true or false")
        return v
    if t in ("int", "num"):
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v or abs(v) == float("inf"):
            raise ValueError(f"{path} must be a number")
        if t == "int":
            if int(v) != v:
                raise ValueError(f"{path} must be a whole number")
            v = int(v)
        if "min" in spec and v < spec["min"] or "max" in spec and v > spec["max"]:
            raise ValueError(f"{path} must be between {spec.get('min')} and {spec.get('max')}")
        return v
    if t == "str":
        if not isinstance(v, str):
            raise ValueError(f"{path} must be text")
        v = re.sub(r"[\x00-\x1f\x7f]", "", v).strip()
        if len(v) > spec.get("maxlen", 200):
            raise ValueError(f"{path} is too long (max {spec.get('maxlen', 200)} characters)")
        return v
    if t == "niche":
        if not isinstance(v, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,39}", v.strip()):
            raise ValueError(f"{path} must be a niche pack id like gaming or podcast")
        return v.strip()
    if t == "enum":
        if v not in spec["values"]:
            raise ValueError(f"{path} must be one of {', '.join(spec['values'])}")
        return v
    if t == "hhmm":
        if not isinstance(v, str) or not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", v.strip()):
            raise ValueError(f"{path} must be a time like 08:00")
        return v.strip()
    if t == "layouts":
        if not isinstance(v, dict) or not v:
            raise ValueError(f"{path} must be an object like {{\"stack\": 60, \"headline\": 40}}")
        out = {}
        for k, w in v.items():
            if k not in LAYOUT_KEYS:
                raise ValueError(f"{path}: unknown look {k!r} (use {', '.join(LAYOUT_KEYS)})")
            if isinstance(w, bool) or not isinstance(w, (int, float)) or w != w or w < 0 or w > 100:
                raise ValueError(f"{path}.{k} must be a number from 0 to 100")
            out[k] = w
        if sum(out.values()) <= 0:
            raise ValueError(f"{path}: at least one look needs a weight above 0")
        return out
    raise ValueError(f"{path}: unsupported type")


def _flatten_patch(patch: dict) -> dict[str, object]:
    """{"clip": {"layouts": {...}}, "ai": {"min_score": 5}} -> {"clip.layouts": {...}, "ai.min_score": 5}."""
    flat: dict[str, object] = {}
    if not isinstance(patch, dict):
        raise ValueError("settings must be a JSON object")
    for sec, body in patch.items():
        if not isinstance(body, dict):
            raise ValueError(f"{sec} must be an object")
        for k, v in body.items():
            flat[f"{sec}.{k}"] = v
    return flat


def _get_path(d: dict, path: str):
    cur = d
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def _set_path(d: dict, path: str, v) -> None:
    parts = path.split(".")
    cur = d
    for part in parts[:-1]:
        cur = cur.setdefault(part, {})
    cur[parts[-1]] = v


def _del_path(d: dict, path: str) -> None:
    parts = path.split(".")
    chain, cur = [], d
    for part in parts[:-1]:
        if not isinstance(cur.get(part), dict):
            return
        chain.append((cur, part))
        cur = cur[part]
    cur.pop(parts[-1], None)
    for parent, part in reversed(chain):   # prune sections left empty
        if not parent[part]:
            del parent[part]


def read_settings_overrides(strict: bool = False) -> dict:
    return _read_override(settings_path(), dict, strict) or {}


def _sanitize_settings(d: dict) -> dict:
    """Drop bad values of the schema keys from a hand-edited settings.json instead of crashing the clipper."""
    out = copy.deepcopy(d)
    for path, spec in SETTINGS_SCHEMA.items():
        v = _get_path(out, path)
        if v is None:
            continue
        try:
            _check_value(path, spec, v)
        except ValueError as e:
            log.warning("settings.json: ignoring %s", e)
            _del_path(out, path)
    return out


def update_settings(patch: dict, toml_path=None) -> dict:
    """Validate a partial update, merge it into data/settings.json atomically, and return what changed.
    A null value removes the override (back to config.toml). Raises ValueError with a readable message."""
    flat = _flatten_patch(patch)
    if not flat:
        raise ValueError("nothing to change")
    clean: dict[str, object] = {}
    for path, v in flat.items():
        spec = SETTINGS_SCHEMA.get(path)
        if spec is None:
            raise ValueError(f"unknown or read-only setting: {path}")
        clean[path] = None if v is None else _check_value(path, spec, v)
    current = read_settings_overrides(strict=True)
    new = copy.deepcopy(current)
    notes: list[str] = []
    for path, v in clean.items():
        if v is None:
            _del_path(new, path)
        else:
            _set_path(new, path, v)
    toml_merged = _toml_merged(toml_path)
    eff = lambda p: (_get_path(new, p) if _get_path(new, p) is not None else _get_path(toml_merged, p))  # noqa: E731
    if float(eff("clip.min_seconds")) >= float(eff("clip.max_seconds")):
        raise ValueError("clip.min_seconds must be smaller than clip.max_seconds")
    lo, hi = eff("instagram.min_minutes_between_posts"), eff("instagram.max_minutes_between_posts")
    if lo is not None and hi is not None and lo > hi:
        _set_path(new, "instagram.max_minutes_between_posts", lo)
        notes.append(f"Instagram max gap raised to {lo} min to match the min gap")
    write_json_atomic(settings_path(), new)
    restart = sorted(p for p in clean if p in RESTART_PATHS)
    return {"changed": sorted(clean), "restart_needed": restart, "notes": notes, "overrides": new}


# ------------------------------------------------------------------ stream list
def _stream_key(url: str) -> str:
    from .sources import parse_source
    return parse_source(url).key


def normalize_stream_url(raw) -> str:
    """http(s) link (or a YouTube @handle) for Twitch / YouTube / Kick, or any site streamlink can handle."""
    if not isinstance(raw, str):
        raise ValueError("url must be text")
    u = raw.strip()
    if re.fullmatch(r"@[A-Za-z0-9._-]{2,60}", u):
        u = "https://www.youtube.com/" + u
    from urllib.parse import urlparse
    p = urlparse(u)
    if p.scheme not in ("http", "https") or not p.hostname or not re.fullmatch(r"[A-Za-z0-9.-]+\.[A-Za-z]{2,}", p.hostname):
        raise ValueError("paste a full http(s) link, or a YouTube @handle")
    if len(u) > 300:
        raise ValueError("link is too long")
    from .sources import parse_source
    try:
        src = parse_source(u)
    except ValueError as e:
        raise ValueError(str(e)) from e
    if src.platform not in KNOWN_PLATFORMS:
        sl = find_bin("streamlink")
        if sl:
            try:
                ok = subprocess.run([sl, "--can-handle-url", u], capture_output=True, timeout=15, **popen_kwargs(low=False)).returncode == 0
            except (OSError, subprocess.TimeoutExpired):
                ok = True   # cannot tell: let the recorder find out
            if not ok:
                raise ValueError("streamlink does not support this site; use a Twitch, YouTube or Kick link or a streamlink site")
    return u


def clean_stream_fields(fields: dict, partial: bool = False) -> dict:
    """Validated name / lang / niche / star / min_messages / enabled. With partial=True only the given keys are returned;
    a None value (or empty name) means 'remove this option'."""
    out: dict = {}
    if "name" in fields:
        n = fields["name"]
        if n is None or n == "":
            out["name"] = None
        elif isinstance(n, str):
            n = re.sub(r"[\x00-\x1f\x7f]", "", n).strip()
            if len(n) > 60:
                raise ValueError("name is too long (max 60 characters)")
            out["name"] = n or None
        else:
            raise ValueError("name must be text")
    if "lang" in fields:
        lg = fields["lang"]
        if lg is None or lg == "":
            lg = "en"
        if not isinstance(lg, str) or not re.fullmatch(r"[a-z]{2,3}(-[A-Za-z]{2,4})?", lg.strip()):
            raise ValueError("language must be a code like en or hi")
        out["lang"] = lg.strip()
    if "niche" in fields:
        nv = fields["niche"]
        if nv is None or (isinstance(nv, str) and nv.strip().lower() in ("", "auto")):
            out["niche"] = None            # Auto: the stream's category (or the default niche) decides
        elif isinstance(nv, str) and re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,39}", nv.strip().lower()):
            out["niche"] = nv.strip().lower()
        else:
            raise ValueError("niche must be a pack id like gaming or podcast, or auto")
    if "star" in fields:
        if not isinstance(fields["star"], bool):
            raise ValueError("star must be true or false")
        out["star"] = fields["star"]
    if "min_messages" in fields:
        m = fields["min_messages"]
        if m is None or m == "":
            out["min_messages"] = None
        elif isinstance(m, bool) or not isinstance(m, (int, float)) or int(m) != m or not 1 <= m <= 1000:
            raise ValueError("chat floor must be a whole number from 1 to 1000")
        else:
            out["min_messages"] = int(m)
    if "enabled" in fields:
        if not isinstance(fields["enabled"], bool):
            raise ValueError("enabled must be true or false")
        out["enabled"] = fields["enabled"]
    return out


def seed_stream_entries(cfg: "Config") -> list[dict]:
    """The current streams as panel entries (used the first time the panel edits the list)."""
    from .sources import parse_source
    out = []
    for u in cfg.streams:
        e = {"url": u}
        e.update({k: v for k, v in cfg.stream_opts.get(u, {}).items() if k != "url"})
        if not e.get("name"):
            nm = parse_source(u, cfg.names).name_hint
            if nm:
                e["name"] = nm
        e["enabled"] = bool(e.get("enabled", True))
        out.append(e)
    return out


def read_stream_entries(cfg: "Config", strict: bool = False) -> tuple[list[dict], bool]:
    """(entries, from_streams_json). Without data/streams.json the entries are seeded from config.toml."""
    data = _read_override(streams_path(), list, strict)
    if data is None:
        return seed_stream_entries(cfg), False
    entries = []
    for e in data:
        if isinstance(e, str):
            e = {"url": e}
        if isinstance(e, dict) and str(e.get("url", "")).strip():
            e = dict(e)
            e["url"] = str(e["url"]).strip()
            e["enabled"] = bool(e.get("enabled", True))
            entries.append(e)
    return entries, True


def write_stream_entries(entries: list[dict]) -> None:
    write_json_atomic(streams_path(), entries)


def _entry_key(e: dict):
    try:
        return _stream_key(e["url"])
    except ValueError:
        return e["url"]


def add_stream(cfg: "Config", url, fields: dict) -> dict:
    u = normalize_stream_url(url)
    clean = {k: v for k, v in clean_stream_fields(fields).items() if v is not None}
    entries, _ = read_stream_entries(cfg, strict=True)
    key = _stream_key(u)
    if any(_entry_key(e) == key for e in entries):
        raise ValueError("that stream is already in the list")
    e = {"url": u, **clean}
    e.setdefault("enabled", True)
    entries.append(e)
    write_stream_entries(entries)
    return {**e, "key": key}


def update_stream(cfg: "Config", key: str, changes: dict) -> dict:
    clean = clean_stream_fields(changes, partial=True)
    if not clean:
        raise ValueError("nothing to change")
    entries, _ = read_stream_entries(cfg, strict=True)
    for e in entries:
        if _entry_key(e) == key:
            for k, v in clean.items():
                if v is None:
                    e.pop(k, None)
                else:
                    e[k] = v
            write_stream_entries(entries)
            return {**e, "key": key}
    raise ValueError("no such stream")


def delete_stream(cfg: "Config", key: str) -> None:
    entries, _ = read_stream_entries(cfg, strict=True)
    keep = [e for e in entries if _entry_key(e) != key]
    if len(keep) == len(entries):
        raise ValueError("no such stream")
    write_stream_entries(keep)


# ------------------------------------------------------------------ loading
def _toml_path(path) -> Path:
    p = Path(path).expanduser() if path else ROOT / "config.toml"
    if not p.is_absolute():
        p = Path.cwd() / p
    if not p.exists():
        fallback = ROOT / "config.example.toml"
        log.warning("%s not found, using %s", p, fallback.name)
        p = fallback
    return p


def _toml_merged(path=None) -> dict:
    with open(_toml_path(path), "rb") as f:
        return _merge(DEFAULTS, tomllib.load(f))


def load(path: str | os.PathLike | None = None, overrides: bool = True) -> Config:
    p = _toml_path(path)
    with open(p, "rb") as f:
        raw = tomllib.load(f)
    merged = _merge(DEFAULTS, raw)
    streams_override = False
    entries = None
    settings = {}
    if overrides:
        settings = _sanitize_settings(read_settings_overrides())
        settings.pop("streams", None)
        merged = _merge(merged, settings)
        entries = _read_override(streams_path(), list)
        if entries is not None:
            streams_override = True
            lst = []
            for e in entries:
                e = {"url": e} if isinstance(e, str) else e
                if isinstance(e, dict) and str(e.get("url", "")).strip() and e.get("enabled", True):
                    if not re.match(r"^https?://", str(e["url"]).strip(), re.I):
                        log.warning("streams.json: skipping %r (links must start with http:// or https://)", e["url"])
                        continue
                    lst.append({k: v for k, v in e.items() if k != "enabled"})
            merged["streams"] = lst
    cfg = Config(merged, p, streams_override)
    cfg.settings_overrides = settings
    cfg.stream_entries = None   # filled lazily by read_stream_entries
    cfg.ensure_dirs()
    from . import secrets as _secrets
    _secrets.configure(cfg)
    return cfg


def refresh(cfg: Config) -> None:
    """Re-read config.toml + both override files and update `cfg` in place. Section objects keep their identity,
    so every thread holding cfg.clip / cfg.youtube / ... sees the new values at its next read. Stream-list
    changes are only recorded here (cfg.streams / stream_opts); the watcher applies them via StreamSet."""
    fresh = load(cfg.path)
    for name in SECTIONS:
        cur, new = getattr(cfg, name), getattr(fresh, name)
        cur.__dict__.update(new.__dict__)
        for k in [k for k in cur.__dict__ if k not in new.__dict__]:
            del cur.__dict__[k]
    for attr in ("streams", "stream_opts", "names", "yt_channels", "streams_override", "settings_overrides"):
        setattr(cfg, attr, getattr(fresh, attr))
    for sec, kv in (cfg.cli_overrides or {}).items():
        getattr(cfg, sec).__dict__.update(kv)


def extra_bin_dirs(platform: str | None = None, env=None) -> list[str]:
    """Folders searched after PATH: this interpreter's own folder (the venv's bin / Scripts, where streamlink lives),
    then the usual package-manager locations for the platform."""
    plat = platform if platform is not None else sys.platform
    env = os.environ if env is None else env
    dirs = [os.path.dirname(sys.executable)]
    if plat == "darwin":
        dirs += [HOMEBREW_BIN, "/usr/local/bin"]
    elif plat.startswith("win"):
        local = env.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
        pf = env.get("ProgramFiles", "C:\\Program Files")
        pdata = env.get("ProgramData", "C:\\ProgramData")
        dirs += [os.path.join(local, "Microsoft", "WinGet", "Links"),
                 os.path.join(pdata, "chocolatey", "bin"),
                 os.path.join(os.path.expanduser("~"), "scoop", "shims")]
        # winget's Gyan.FFmpeg / BtbN packages unpack into versioned folders under Packages
        import glob
        for pat in ("Gyan.FFmpeg*", "BtbN.FFmpeg*", "*FFmpeg*"):
            dirs += sorted(glob.glob(os.path.join(local, "Microsoft", "WinGet", "Packages", pat, "*", "bin")), reverse=True)
            dirs += sorted(glob.glob(os.path.join(local, "Microsoft", "WinGet", "Packages", pat, "bin")), reverse=True)
        dirs += [os.path.join(pf, "ffmpeg", "bin"), "C:\\ffmpeg\\bin"]
    else:
        dirs += ["/usr/local/bin", "/usr/bin", os.path.expanduser("~/.local/bin")]
    out, seen = [], set()
    for d in dirs:
        if d and d not in seen:
            seen.add(d)
            out.append(d)
    return out


def _exe_names(name: str, platform: str | None = None) -> list[str]:
    plat = platform if platform is not None else sys.platform
    if plat.startswith("win") and not os.path.splitext(name)[1]:
        return [name + ext for ext in (".exe", ".cmd", ".bat", "")]
    return [name]


def find_bin(name: str) -> str | None:
    """Locate an executable: an absolute path as given, then PATH, then extra_bin_dirs() (venv folder, Homebrew on
    macOS; venv Scripts, WinGet, Chocolatey, Scoop on Windows). Windows file extensions are handled."""
    if os.path.isabs(name) and os.access(name, os.X_OK):
        return name
    found = shutil.which(name)
    if found:
        return found
    for d in extra_bin_dirs():
        for n in _exe_names(name):
            cand = os.path.join(d, n)
            if os.path.isfile(cand) and os.access(cand, os.X_OK):
                return cand
    return None


def resolve_ai_cli(configured: str) -> str:
    """The Claude Code CLI to run: the configured path when it exists, else `claude` on PATH or in the usual install
    folders (~/.local/bin, %APPDATA%\\npm on Windows). Falls back to the configured value so messages stay readable."""
    conf = str(Path(os.path.expanduser(str(configured or "claude"))))
    cands = [conf] + ([conf + ext for ext in (".exe", ".cmd")] if sys.platform.startswith("win") else [])
    for c in cands:
        if os.path.isfile(c):
            return c
    found = find_bin("claude")
    if found:
        return found
    if sys.platform.startswith("win"):
        for d in (os.path.join(os.path.expanduser("~"), ".local", "bin"),
                  os.path.join(os.environ.get("APPDATA", ""), "npm")):
            for n in ("claude.exe", "claude.cmd"):
                if d and os.path.isfile(os.path.join(d, n)):
                    return os.path.join(d, n)
    return conf


def setup_logging(cfg: Config, level=logging.INFO):
    class Fmt(logging.Formatter):
        def format(self, rec):
            rec.chan = rec.name.split(".", 1)[-1] if rec.name.startswith("clipper") else rec.name
            return super().format(rec)

    fmt = Fmt("%(asctime)s %(levelname)-5s [%(chan)s] %(message)s", "%Y-%m-%d %H:%M:%S")
    root = logging.getLogger("clipper")
    root.setLevel(level)
    for h in list(root.handlers):
        root.removeHandler(h)
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    root.addHandler(sh)
    cfg.logs_dir.mkdir(parents=True, exist_ok=True)
    fh = logging.FileHandler(cfg.logs_dir / "clipper.log", encoding="utf-8")
    fh.setFormatter(fmt)
    root.addHandler(fh)
    root.propagate = False
