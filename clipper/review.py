"""Local clip review page: watch queued clips, edit title/description, post, reject or restore.

Standard library only. Binds to 127.0.0.1. Run with `serve(cfg, port=8765)`.
"""
from __future__ import annotations

import base64
import hmac
import json
import logging
import os
import re
import threading
import time
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import accounts, edits, export, instagram, niches, notify, posting, review_accounts, youtube, watermark
from . import config as C
from . import secrets as _secrets
from .platform_utils import secure_chmod
from .store import Store

log = logging.getLogger("clipper.review")

ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
MEDIA_FILES = {"clip.mp4": "video/mp4", "thumb.jpg": "image/jpeg"}
MAX_BODY = 64 * 1024
PLAYBOOK_MAX_BODY = 256 * 1024
PLAYBOOK_MAX_CHARS = 100_000
JOB_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,95}$")
VOD_HOSTS = ("youtube.com", "youtu.be", "twitch.tv", "kick.com")
TITLE_MAX = 100
DESC_MAX = 5000
POSTABLE = ("pending", "rejected", "failed")
STATUS_TABS = ("pending", "uploaded", "rejected", "skipped", "failed")
_inflight: set[str] = set()
_inflight_lock = threading.Lock()
CLIENT_SECRET_MAX_BODY = 24 * 1024
COOKIE = "clipper_ui"
UI_KEY_FILE = "ui_key"
SEC_HEADERS = {"X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY"}
UNAUTH_MSG = "Open the link the review command printed in Terminal (it ends with ?key=...)."


# ---------------------------------------------------------------- UI key: only whoever has the Terminal link gets in
def ui_key_path(cfg) -> Path:
    return Path(cfg.data_dir) / UI_KEY_FILE


def load_ui_key(cfg, rotate: bool = False) -> str:
    """data/ui_key (0600): 32 random url-safe bytes, created once. rotate=True replaces it."""
    p = ui_key_path(cfg)
    if not rotate:
        try:
            k = p.read_text(encoding="utf-8").strip()
            if len(k) >= 32:
                return k
        except OSError:
            pass
    k = base64.urlsafe_b64encode(os.urandom(32)).decode().rstrip("=")
    C.write_text_atomic(p, k + "\n")
    secure_chmod(p, 0o600)
    return k


def ui_url(cfg, port: int) -> str:
    """The local link that sets the cookie. Printed in Terminal; never logged elsewhere."""
    return f"http://127.0.0.1:{port}/?key={load_ui_key(cfg)}"


def save_text(store: Store, clip_id: str, title: str, description: str):
    """UPDATE title/description through the store's own locked connection helper."""
    store._run("UPDATE clips SET title=?, description=? WHERE id=?", (title, description, clip_id))


def _clean_text(payload: dict, clip: dict) -> tuple[str, str]:
    title = payload.get("title", clip.get("title") or "")
    desc = payload.get("description", clip.get("description") or "")
    if not isinstance(title, str) or not isinstance(desc, str):
        raise ValueError("title and description must be strings")
    title = " ".join(title.split())
    if not title:
        raise ValueError("title cannot be empty")
    if len(title) > TITLE_MAX:
        raise ValueError(f"title is {len(title)} chars (max {TITLE_MAX})")
    if len(desc) > DESC_MAX:
        raise ValueError(f"description too long (max {DESC_MAX})")
    return title, desc


BRAIN_KEYS = ("scroll_stop", "emotion", "surprise", "humor", "clarity", "payoff", "talkability", "shareability", "rewatch")


def _obj(v):
    """A JSON object from a DB cell (str) or an already parsed dict; None when missing or malformed."""
    if isinstance(v, (bytes, bytearray)):
        v = v.decode("utf-8", "replace")
    if isinstance(v, str):
        try:
            v = json.loads(v)
        except ValueError:
            return None
    return v if isinstance(v, dict) else None


def _num(v, lo=0.0, hi=10.0):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return None if x != x else max(lo, min(hi, x))


def _brain_fields(c: dict, ai: dict) -> dict:
    """brain / brain_score / senses / niche for the page: read defensively (old clips have none of them), clamp and trim."""
    ai = ai if isinstance(ai, dict) else {}
    out = {"brain": None, "brain_score": None, "senses": None, "niche": str(c.get("niche") or ai.get("niche") or "")[:60]}
    b = _obj(c.get("brain")) or _obj(ai.get("brain"))
    if b:
        vals = {k: _num(b.get(k)) for k in BRAIN_KEYS}
        if any(v is not None for v in vals.values()):
            out["brain"] = {k: (None if v is None else round(v, 1)) for k, v in vals.items()}
    bs = _num(c.get("brain_score"))
    if bs is None and out["brain"]:
        bs = _num(ai.get("brain_score"))
    out["brain_score"] = None if bs is None else round(bs, 2)
    s = _obj(c.get("senses")) or _obj(ai.get("senses"))
    if s:
        why = []
        for w in (s.get("why") if isinstance(s.get("why"), list) else [])[:12]:
            if isinstance(w, dict) and _num(w.get("t"), 0, 3600) is not None and str(w.get("label") or "").strip():
                why.append({"t": round(_num(w.get("t"), 0, 3600), 1), "label": str(w["label"]).strip()[:40]})
        out["senses"] = {"why": why, "peak_t": _num(s.get("peak_t"), 0, 3600),
                         "budget": str(s.get("budget") or "")[:40], "reason": str(s.get("reason") or "")[:400]}
    return out


def _public(c: dict, now: float, held: str = "", rank: int | None = None) -> dict:
    ai = {}
    try:
        ai = json.loads(c.get("ai_json") or "{}") or {}
    except ValueError:
        pass
    reason = c.get("reason") or ai.get("reason") or ""
    d = {k: c.get(k) for k in ("id", "channel", "stream_key", "display_name", "platform", "title", "description",
                               "status", "score", "duration", "url", "error", "created_wall", "uploaded_wall", "game")}
    d["reason"] = reason
    d["held"] = held
    d["rank"] = rank
    d["age_s"] = max(0, now - (c.get("created_wall") or now))
    try:
        _ai = json.loads(c.get("ai_json") or "{}") or {}
    except ValueError:
        _ai = {}
    d["banger"], d["star"] = bool(_ai.get("banger")), bool(_ai.get("star"))
    d["hook"] = str(_ai.get("hook") or "")   # new clips: the premise without markers
    d["premise"] = bool(_ai.get("premise"))
    d["event"], d["theme"] = str(c.get("event") or _ai.get("event") or ""), str(c.get("theme") or _ai.get("theme") or "")
    f = youtube.clip_flags(c)
    d["sensitive"], d["sensitive_reason"], d["yt_channel"] = f["sensitive"], f["sensitive_reason"], f["yt_channel"]
    d["ig_status"], d["ig_url"], d["ig_error"] = c.get("ig_status") or "", c.get("ig_url") or "", c.get("ig_error") or ""
    d["ig_progress"] = instagram.PROGRESS.get(c["id"], "") if d["ig_status"] == "posting" else ""
    d["has_video"] = bool(c.get("path")) and c.get("status") != "skipped"
    d.update(_brain_fields(c, _ai))
    return d


class Handler(BaseHTTPRequestHandler):
    server_version = "ClipReview/1"
    protocol_version = "HTTP/1.1"

    # -------- plumbing
    @property
    def cfg(self):
        return self.server.cfg

    @property
    def store(self) -> Store:
        return self.server.store

    def log_message(self, fmt, *args):
        # route only: never a query string (it can carry ?key=) and never a body
        log.debug("%s %s %s", self.address_string(), self.command, (getattr(self, "path", "") or "").partition("?")[0])

    def _send(self, code: int, body: bytes, ctype: str, extra: dict | None = None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if self.close_connection:
            self.send_header("Connection", "close")
        for k, v in SEC_HEADERS.items():
            self.send_header(k, v)
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def redirect(self, location: str):
        self._send(302, b"", "text/plain", {"Location": location})

    # -------- security gate: Host check, UI key cookie
    def _reject(self, code: int, text: str, api: bool = False):
        self.close_connection = True
        if api:
            return self._json({"ok": False, "error": text}, code)
        body = ("<!doctype html><meta charset=utf-8><title>Locked</title><body style='font:16px system-ui;padding:40px;"
                f"max-width:560px'><h2>Locked</h2><p>{review_accounts._esc(text)}</p>").encode()
        return self._send(code, body, "text/html; charset=utf-8")

    def _host_ok(self) -> bool:
        port = self.server.server_address[1]
        host = (self.headers.get("Host") or "").strip().lower()
        return host in (f"127.0.0.1:{port}", f"localhost:{port}")

    def _cookie_ok(self) -> bool:
        from http.cookies import SimpleCookie
        raw = self.headers.get("Cookie") or ""
        try:
            jar = SimpleCookie(raw)
        except Exception:  # noqa: BLE001
            return False
        m = jar.get(COOKIE)
        return bool(m) and hmac.compare_digest(m.value.encode(), self.server.ui_key.encode())

    def _gate(self, post: bool = False) -> bool:
        """True when the request may continue. Otherwise the response (421 / 302 cookie / 401) is already sent."""
        if not self._host_ok():
            if post:
                self._discard_post_body()
            self.close_connection = True
            self._send(421, b"Misdirected request: open the review page at http://127.0.0.1:<port>/", "text/plain")
            return False
        path, _, query = self.path.partition("?")
        if not post and "key=" in query:
            from urllib.parse import parse_qsl, urlencode
            pairs = parse_qsl(query, keep_blank_values=True)
            given = next((v for k, v in pairs if k == "key"), "")
            if given and hmac.compare_digest(given.encode(), self.server.ui_key.encode()):
                rest = urlencode([(k, v) for k, v in pairs if k != "key"])
                loc = "/" + path.lstrip("/") + ("?" + rest if rest else "")
                self._send(302, b"", "text/plain", {
                    "Location": loc, "Set-Cookie": f"{COOKIE}={self.server.ui_key}; HttpOnly; SameSite=Lax; Path=/"})
                return False
        if not self._cookie_ok():
            if post:
                self._discard_post_body()
            self._reject(401, UNAUTH_MSG, api=path.startswith("/api/"))
            return False
        return True

    def _json(self, obj, code: int = 200):
        self._send(code, json.dumps(obj, default=str).encode(), "application/json; charset=utf-8")

    def _err(self, code: int, msg: str):
        self._json({"ok": False, "error": msg}, code)

    def _discard_post_body(self) -> bool:
        """Discard a small rejected POST body before closing the connection.

        Closing an HTTP/1.1 socket with unread request bytes can produce a TCP
        reset instead of delivering the rejection response, notably on Windows.
        Keep the discard bounded to the largest supported application payload.
        """
        if self.headers.get("Transfer-Encoding"):
            return False
        raw_length = self.headers.get("Content-Length")
        if raw_length is None:
            return True
        try:
            remaining = int(raw_length)
        except (TypeError, ValueError):
            return False
        if remaining < 0 or remaining > PLAYBOOK_MAX_BODY:
            return False
        while remaining:
            chunk = self.rfile.read(min(64 * 1024, remaining))
            if not chunk:
                return False
            remaining -= len(chunk)
        return True

    def _sync_cfg(self):
        """Pick up data/settings.json changes (e.g. caps shown in the header) without restarting this server."""
        try:
            st = C.override_stamp()
            if st != getattr(self.server, "stamp", None):
                self.server.stamp = st
                C.refresh(self.server.cfg)
        except Exception:  # noqa: BLE001
            log.exception("config refresh failed")

    # -------- GET
    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        try:
            if not self._gate():
                return
            path, _, query = self.path.partition("?")
            self._sync_cfg()
            if path == "/":
                return self._send(200, PAGE.encode(), "text/html; charset=utf-8")
            if path == "/api/clips":
                return self._api_clips(query)
            if path == "/api/settings":
                return self._get_settings()
            if path == "/api/streams":
                return self._get_streams()
            if path == "/api/playbook":
                return self._get_playbook()
            if path == "/api/niches":
                return self._get_niches()
            mn = re.fullmatch(r"/api/niches/([a-z0-9_-]{1,40})/playbook", path)
            if mn:
                return self._get_niche_playbook(mn.group(1))
            if path == "/api/vod":
                return self._get_vod()
            if path == "/api/trends":
                return self._get_trends()
            if path == "/api/accounts":
                return review_accounts.get_accounts(self)
            if path == "/api/ai":
                return review_accounts.get_ai(self)
            if path == "/api/ai/keys":
                return review_accounts.get_ai_keys(self)
            m = re.fullmatch(r"/api/ai/key-pool/([a-z0-9_-]+)", path)
            if m:
                return review_accounts.get_key_pool(self, m.group(1))
            if path == "/api/setup":
                return review_accounts.get_setup(self)
            if path == "/api/diagnostics":
                return self._send(200, review_accounts.diagnostics_text(self.cfg, self.store, self._watcher()).encode(),
                                  "text/plain; charset=utf-8")
            if path == "/oauth/google/start":
                return review_accounts.google_start(self, query)
            if path == "/oauth/google/callback":
                return review_accounts.google_callback(self, query)
            m = re.fullmatch(r"/api/meta/([^/]+)/accounts", path)
            if m:
                return review_accounts.meta_accounts(self, m.group(1))
            m = re.fullmatch(r"/media/([^/]+)/([^/]+)", path)
            if m:
                if m.group(2) == "download":
                    return self._media(m.group(1), "clip.mp4", download=True)
                return self._media(m.group(1), m.group(2))
            m = re.fullmatch(r"/api/clips/([^/]+)/caption", path)
            if m:
                return self._caption(m.group(1))
            self._err(404, "not found")
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
        except Exception as e:  # noqa: BLE001
            log.exception("GET failed")
            self._err(500, str(e))

    def _counts(self, now: float) -> dict:
        rows = self.store._run("SELECT status, COUNT(*) n FROM clips GROUP BY status", (), "all")
        counts = {r["status"]: r["n"] for r in rows}
        accts = accounts.list(self.cfg)
        chans, light = [], []
        for a in accts:
            today, cap = self.store.posts_since(a["id"], now - 86400), posting.cap_today(a, self.store, now)
            st = accounts.state(self.cfg, a, now)
            light.append({"id": a["id"], "name": a.get("name"), "platform": a["platform"], "handle": a.get("handle"),
                          "mode": a.get("mode"), "enabled": a.get("enabled", True), "state": st, "today": today, "cap": cap})
            if a["platform"] == "youtube":
                chans.append({"name": posting.legacy_channel(a), "id": a["id"], "title": a.get("name") or a["id"],
                              "today": today, "cap": cap})
        yts = [x for x in light if x["platform"] == "youtube"]
        igs = [x for x in light if x["platform"] == "instagram"]
        ig_on = any(x["state"] in ("connected", "error") for x in igs)
        ig = {"connected": ig_on, "username": str((igs[0].get("handle") or igs[0].get("name") or "")).lstrip("@") if igs else "",
              "today": sum(x["today"] for x in igs), "cap": sum(x["cap"] for x in igs)}
        return {"ig": ig, "counts": counts, "uploads_today": sum(x["today"] for x in yts),
                "cap": sum(x["cap"] for x in yts), "channels": chans, "accounts": light, "now": now,
                "watermark": {"on": bool(self.cfg.watermark.enabled), "text": watermark.text_for(self.cfg, None) or ""}}

    def _api_clips(self, query: str):
        from urllib.parse import parse_qs
        status = (parse_qs(query).get("status") or ["pending"])[0]
        if status not in STATUS_TABS and status != "uploading":
            return self._err(400, "bad status")
        now = time.time()
        if status == "pending":
            ranked = youtube.rank_pending(self.store, self.cfg.youtube, now)
            pairs = [(c, _public(c, now, reason, i + 1)) for i, (c, _pr, reason) in enumerate(ranked)]
        else:
            rows = self.store.list(status)
            key = "uploaded_wall" if status == "uploaded" else "created_wall"
            rows.sort(key=lambda c: -(c.get(key) or 0))
            pairs = [(c, _public(c, now)) for c in rows]
        posts = self.store.posts_for_clips([c["id"] for c, _ in pairs])
        accts = accounts.list(self.cfg)
        live = [a for a in accts if a.get("enabled", True)]
        names = {a["id"]: a.get("name") or a["id"] for a in accts}
        for c, d in pairs:
            mine = posts.get(c["id"], [])
            d["posts"] = [{"account_id": p["account_id"], "account_name": names.get(p["account_id"], p["account_id"]),
                           "platform": p["platform"], "status": p["status"], "url": p.get("url") or "",
                           "error": _secrets.scrub(p.get("error") or "")} for p in mine]
            d["eligible_accounts"] = [a["id"] for a in live if posting.eligible(self.cfg, a, c, self.store, now, mine)[0]] \
                if c["status"] == "pending" else []
        out = self._counts(now)
        out.update({"status": status, "clips": [d for _c, d in pairs]})
        self._json(out)

    def _caption(self, clip_id: str):
        clip = self.store.get(clip_id) if ID_RE.match(clip_id) else None
        if not clip:
            return self._err(404, "no such clip")
        self._json({"caption": export.social_caption(clip, self.cfg)})

    def _media(self, clip_id: str, name: str, download: bool = False):
        if not ID_RE.match(clip_id) or name not in MEDIA_FILES:
            return self._err(404, "not found")
        clip = self.store.get(clip_id)
        if not clip:
            return self._err(404, "not found")
        base = Path(self.cfg.clips_dir).resolve()
        f = (base / clip_id / name).resolve()
        if f.parent.parent != base or not f.is_file():
            return self._err(404, "not found")
        if download and name == "clip.mp4" and watermark.text_for(self.cfg, None):
            try:  # the global watermark goes on downloads too (posts get each account's own text)
                w = Path(watermark.path_for(self.cfg, dict(clip, path=str(f)), None)).resolve()
                if w.is_file() and base in w.parents:
                    f = w
            except Exception as e:  # noqa: BLE001
                log.warning("watermark for download failed, sending the clean clip: %s", e)
        size = f.stat().st_size
        ctype = MEDIA_FILES[name]
        start, end, code = 0, size - 1, 200
        rng = self.headers.get("Range")
        if rng:
            m = re.fullmatch(r"bytes=(\d*)-(\d*)", rng.strip())
            if not m or (not m.group(1) and not m.group(2)):
                return self._send(416, b"", "text/plain", {"Content-Range": f"bytes */{size}"})
            if m.group(1):
                start = int(m.group(1))
                end = int(m.group(2)) if m.group(2) else size - 1
            else:  # suffix range
                start = max(0, size - int(m.group(2)))
            end = min(end, size - 1)
            if start >= size or start > end:
                return self._send(416, b"", "text/plain", {"Content-Range": f"bytes */{size}"})
            code = 206
        length = end - start + 1
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        self.send_header("Cache-Control", "private, max-age=300")
        for k, v in SEC_HEADERS.items():
            self.send_header(k, v)
        if download:
            fn = re.sub(r'[^A-Za-z0-9._-]', "_", export.clip_filename(clip)) + ".mp4"
            self.send_header("Content-Disposition", f'attachment; filename="{fn}"')
        if code == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        if self.command == "HEAD":
            return
        try:
            with open(f, "rb") as fh:
                fh.seek(start)
                left = length
                while left > 0:
                    chunk = fh.read(min(256 * 1024, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    # -------- POST
    def _origin_ok(self) -> bool:
        origin = self.headers.get("Origin")
        if origin is None:
            return True
        port = self.server.server_address[1]
        return origin in (f"http://127.0.0.1:{port}", f"http://localhost:{port}")

    def do_POST(self):
        try:
            if not self._gate(post=True):
                return
            if self.headers.get("X-Review") != "1":
                self._discard_post_body()
                self.close_connection = True
                return self._err(403, "missing X-Review header")
            if not self._origin_ok():
                self._discard_post_body()
                self.close_connection = True
                return self._err(403, "bad origin")
            try:
                n = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                return self._err(400, "bad content-length")
            route = self.path.partition("?")[0]
            if n > (PLAYBOOK_MAX_BODY if route == "/api/playbook" else
                    CLIENT_SECRET_MAX_BODY if route == "/api/google/client-secret" else MAX_BODY):
                self._discard_post_body()
                self.close_connection = True
                return self._err(413, "body too large")
            raw = self.rfile.read(n) if n else b""
            try:
                payload = json.loads(raw.decode() or "{}")
            except ValueError:
                return self._err(400, "invalid JSON")
            if not isinstance(payload, dict):
                return self._err(400, "JSON object expected")
            self._sync_cfg()
            if route == "/api/export":
                return self._do_export()
            if route == "/api/settings":
                return self._post_settings(payload)
            if route == "/api/streams":
                return self._post_streams(payload)
            if route == "/api/playbook":
                return self._post_playbook(payload)
            if route == "/api/vod":
                return self._post_vod(payload)
            if route.startswith("/api/trends/"):
                return self._post_trends(route, payload)
            mv = re.fullmatch(r"/api/vod/([^/]+)/cancel", route)
            if mv:
                return self._post_vod_cancel(mv.group(1))
            if route == "/api/ai/test":
                return review_accounts.post_ai_test(self)
            if route == "/api/ai/models":
                return review_accounts.post_ai_models(self, payload)
            if route == "/api/ai/switch":
                return review_accounts.post_ai_switch(self, payload)
            if route == "/api/google/client-secret":
                return review_accounts.post_client_secret(self, payload)
            if route == "/api/meta/connect":
                return review_accounts.meta_connect(self, payload)
            if route == "/api/instagram/add":
                return review_accounts.instagram_add(self, payload)
            m = re.fullmatch(r"/api/meta/([^/]+)/remove", route)
            if m:
                return review_accounts.meta_remove(self, m.group(1), payload)
            m = re.fullmatch(r"/api/accounts/([^/]+)(?:/(remove|test))?", route)
            if m:
                if m.group(2) == "remove":
                    return review_accounts.remove_account(self, m.group(1))
                if m.group(2) == "test":
                    return review_accounts.test_account(self, m.group(1))
                return review_accounts.post_account(self, m.group(1), payload)
            m = re.fullmatch(r"/api/keys/pool/([a-z0-9_-]+)/(add|remove|move)", route)
            if m:
                return review_accounts.post_key_pool(self, m.group(1), m.group(2), payload)
            m = re.fullmatch(r"/api/keys/([^/]+?)(/remove)?", route)
            if m:
                return review_accounts.post_key(self, m.group(1), payload, bool(m.group(2)))
            m = re.fullmatch(r"/api/clips/([^/]+)/(post|post-ig|post-to|reject|restore|save)", route)
            if not m or not ID_RE.match(m.group(1)):
                return self._err(404, "not found")
            clip = self.store.get(m.group(1))
            if not clip:
                return self._err(404, "no such clip")
            getattr(self, "_do_" + m.group(2).replace("-", "_"))(clip, payload)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
        except Exception as e:  # noqa: BLE001
            log.exception("POST failed")
            self._err(500, str(e))

    # -------- control panel: settings, streams, playbook, past streams
    def _watcher(self) -> dict:
        """Is `clipper watch` running? (data/status.json is rewritten every 15 s by its reporter.)"""
        try:
            st = json.loads((Path(self.cfg.data_dir) / "status.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {"running": False, "live": {}, "streams": None}
        running = time.time() - float(st.get("updated", 0) or 0) < 60
        live = {x.get("key"): x for x in st.get("live", []) if isinstance(x, dict)} if running else {}
        return {"running": running, "live": live, "streams": st.get("streams") if running else None,
                "pid": st.get("pid"), "updated": st.get("updated")}

    def _connections(self) -> dict:
        """Connection state from the accounts registry: never a token, never a secret."""
        yt = []
        expiry = float(getattr(self.cfg.youtube, "login_expiry_days", 7) or 0)
        for a in accounts.list(self.cfg, "youtube"):
            st = accounts.state(self.cfg, a)
            left = accounts.login_days_left(self.cfg, a)
            shown = "not_signed_in" if st == "not_connected" else ("expired" if left is not None and left <= 0 else "signed_in")
            yt.append({"name": posting.legacy_channel(a), "id": a["id"], "title": a.get("name"), "state": shown,
                       "days_left": left})
        igs = accounts.list(self.cfg, "instagram")
        ig = {"connected": any(accounts.state(self.cfg, a) in ("connected", "error") for a in igs),
              "username": str((igs[0].get("handle") or igs[0].get("name") or "") if igs else "").lstrip("@"),
              "enabled": bool(getattr(self.cfg.instagram, "enabled", True))}
        return {"youtube": yt, "instagram": ig}

    def _get_settings(self):
        eff = C.load(self.cfg.path)
        base = C.load(self.cfg.path, overrides=False)
        over = C.read_settings_overrides()

        def pick(c):
            out = {}
            for path in C.SETTINGS_SCHEMA:
                sec, key = path.split(".", 1)
                out.setdefault(sec, {})[key] = getattr(getattr(c, sec), key, None)
            return out
        music = {m: len(edits.music_tracks(eff, m)) for m in ("emotional", "hype", "chill")}
        w = self._watcher()
        self._json({"ok": True, "settings": pick(eff), "defaults": pick(base),
                    "overrides": over, "from_override": sorted(p for p in C.SETTINGS_SCHEMA if C._get_path(over, p) is not None),
                    "connections": self._connections(), "music": music,
                    "watcher": {"running": w["running"]}, "restart_paths": sorted(C.RESTART_PATHS)})

    def _get_niches(self):
        self._json({"ok": True, "default": niches.default_id(self.cfg), "packs": niches.list_packs(self.cfg)})

    def _get_niche_playbook(self, niche_id):
        """Read-only view of one niche's live playbook (data/playbooks/<id>.md, seeded on first use)."""
        if not niches.exists(self.cfg, niche_id):
            return self._err(404, "no such niche")
        pack = niches.get(self.cfg, niche_id)
        text = niches.read_playbook(self.cfg, niche_id)
        self._json({"ok": True, "id": pack.id, "name": pack.name, "text": text, "chars": len(text),
                    "path": str(niches.playbook_path(self.cfg, niche_id))})

    def _post_settings(self, payload):
        patch = payload.get("settings") if isinstance(payload.get("settings"), dict) else payload
        nd = (patch.get("niche") or {}).get("default") if isinstance(patch.get("niche"), dict) else None
        if isinstance(nd, str) and nd.strip() and not niches.exists(self.cfg, nd):
            return self._err(400, f"unknown niche '{nd.strip()[:40]}'")
        try:
            r = C.update_settings(patch, self.cfg.path)
        except ValueError as e:
            return self._err(400, str(e))
        self.server.stamp = None   # force this server to re-read next request
        self._propagate_old_settings(r["changed"])
        running = self._watcher()["running"]
        if r["restart_needed"]:
            msg = "saved, takes effect after restarting the clipper"
        elif running:
            msg = "saved, live now (the running clipper reloads within about 10 seconds)"
        else:
            msg = "saved; the clipper is not running, so it applies when you start it"
        self._json({"ok": True, "changed": r["changed"], "restart_needed": r["restart_needed"], "notes": r["notes"],
                    "live": running and not r["restart_needed"], "message": msg})

    OLD_KEY_MAP = {"youtube.autopost": ("youtube", "mode"), "instagram.autopost": ("instagram", "mode"),
                   "youtube.max_uploads_per_day": ("youtube", "limits", "posts_per_day"),
                   "instagram.max_posts_per_day": ("instagram", "limits", "posts_per_day"),
                   "youtube.min_score_autopost": ("youtube", "criteria", "min_score"),
                   "instagram.min_score_autopost": ("instagram", "criteria", "min_score"),
                   "instagram.min_minutes_between_posts": ("instagram", "limits", "min_gap_min")}

    def _propagate_old_settings(self, changed):
        """The Settings panel's old posting boxes keep working: a changed value is applied to every account of that
        platform (each account's own page is the better place now)."""
        eff = C.load(self.cfg.path)
        for path in changed:
            spec = self.OLD_KEY_MAP.get(path)
            if not spec:
                continue
            plat, group, *key = spec if len(spec) == 3 else (spec[0], spec[1])
            sec, k = path.split(".", 1)
            v = getattr(getattr(eff, sec), k)
            for a in accounts.list(self.cfg, plat):
                if group == "mode":
                    patch = {"mode": "auto" if v else "manual"}
                else:
                    patch = {group: {key[0]: v}}
                try:
                    accounts.update(self.cfg, a["id"], patch)
                except accounts.AccountError as e:
                    log.info("old setting %s not applied to %s: %s", path, a["id"], e)

    def _streams_view(self) -> dict:
        from .sources import parse_source
        entries, from_file = C.read_stream_entries(self.cfg)
        w = self._watcher()
        out = []
        for e in entries:
            try:
                src = parse_source(e["url"])
                key, plat, handle = src.key, src.platform, src.handle
            except ValueError:
                key, plat, handle = e["url"], "other", ""
            lv = w["live"].get(key) or {}
            out.append({"key": key, "url": e["url"], "name": e.get("name") or "", "lang": str(e.get("lang") or "en"),
                        "niche": niches.clean_id(e.get("niche")),
                        "star": bool(e.get("star", False)), "min_messages": e.get("min_messages"),
                        "enabled": bool(e.get("enabled", True)), "platform": plat, "handle": handle,
                        "live": (bool(lv) if w["running"] else None), "title": lv.get("title") or "", "game": lv.get("game") or ""})
        return {"ok": True, "streams": out, "source": "streams.json" if from_file else "config.toml",
                "watcher": {"running": w["running"]}}

    def _get_streams(self):
        self._json(self._streams_view())

    def _post_streams(self, payload):
        action = payload.get("action")
        try:
            for src in (payload, payload.get("changes") if isinstance(payload.get("changes"), dict) else {}):
                nv = niches.clean_id(src.get("niche")) if src.get("niche") is not None else ""
                if nv and not niches.exists(self.cfg, nv):
                    raise ValueError(f"unknown niche '{nv[:40]}'")
            if action == "add":
                fields = {k: payload[k] for k in ("name", "lang", "niche", "star", "min_messages") if k in payload}
                if "star" in fields and fields["star"] is None:
                    fields.pop("star")
                if fields.get("lang") in ("", None):
                    fields.pop("lang", None)
                e = C.add_stream(self.cfg, payload.get("url"), fields)
                done = f"added {e.get('name') or e['url']}"
            elif action == "update":
                key = payload.get("key")
                if not isinstance(key, str) or not key:
                    raise ValueError("key is required")
                ch = payload.get("changes")
                if not isinstance(ch, dict):
                    raise ValueError("changes must be an object")
                C.update_stream(self.cfg, key, ch)
                done = "saved"
            elif action == "delete":
                key = payload.get("key")
                if not isinstance(key, str) or not key:
                    raise ValueError("key is required")
                C.delete_stream(self.cfg, key)
                done = "removed"
            else:
                raise ValueError("action must be add, update or delete")
        except ValueError as e:
            return self._err(400, str(e))
        self.server.stamp = None
        v = self._streams_view()
        v["message"] = done + (", live within about 10 seconds" if v["watcher"]["running"]
                               else ", applies when the clipper starts")
        self._json(v)

    # playbook
    def _playbook_path(self) -> Path | None:
        """The default niche's live playbook (the one most clips use; other niches are read-only in Settings > Niches)."""
        return niches.playbook_path(self.cfg, niches.default_id(self.cfg))

    def _backup_dir(self) -> Path:
        return Path(self.cfg.data_dir) / "playbook-backups"

    def _get_playbook(self):
        p = self._playbook_path()
        if p is None:
            return self._err(409, "no playbook_file is set under [ai] in config.toml")
        try:
            text = p.read_text(encoding="utf-8")
        except FileNotFoundError:
            text = ""
        except OSError as e:
            return self._err(500, f"cannot read the playbook: {e.__class__.__name__}")
        backups = sorted((b.name for b in self._backup_dir().glob("playbook-*.md")), reverse=True)[:10]
        self._json({"ok": True, "text": text, "chars": len(text), "path": str(p), "backups": backups,
                    "prompt_limit": 3500})

    def _post_playbook(self, payload):
        p = self._playbook_path()
        if p is None:
            return self._err(409, "no playbook_file is set under [ai] in config.toml")
        text = payload.get("text")
        if not isinstance(text, str):
            return self._err(400, "text must be a string")
        if "\x00" in text:
            return self._err(400, "text contains an invalid character")
        if len(text) > PLAYBOOK_MAX_CHARS:
            return self._err(400, f"playbook too long ({len(text)} characters, max {PLAYBOOK_MAX_CHARS})")
        text = text.replace("\r\n", "\n")
        backup = None
        try:
            if p.exists():
                bd = self._backup_dir()
                bd.mkdir(parents=True, exist_ok=True)
                backup = bd / time.strftime("playbook-%Y%m%d-%H%M%S.md")
                n = 1
                while backup.exists():
                    backup = bd / time.strftime(f"playbook-%Y%m%d-%H%M%S-{n}.md")
                    n += 1
                backup.write_bytes(p.read_bytes())
            C.write_text_atomic(p, text)
        except OSError as e:
            return self._err(500, f"could not save the playbook: {e.__class__.__name__}")
        note = "" if len(text.strip()) <= 3500 else f" Only the first 3500 characters reach the AI prompt ({len(text.strip())} written)."
        self._json({"ok": True, "message": "saved, live now (the AI reads the playbook fresh on every clip)." + note,
                    "backup": backup.name if backup else None, "chars": len(text)})

    # trend radar (clipper/trends.py): the Trends section of the settings panel
    def _get_trends(self):
        from . import trends
        tc = self.cfg.trends
        prop = trends.load_proposal(self.cfg)
        out = {"ok": True, "latest": trends.load_latest(self.cfg), "watchlist": trends.load_watchlist(self.cfg),
               "proposal": prop, "has_api_key": trends.has_api_key(self.cfg),
               "next_run": trends.next_run(self.cfg),
               "running": trends.bg_active() or trends.is_running(self.cfg),
               "watcher": {"running": self._watcher()["running"]},
               "settings": {"enabled": bool(tc.enabled), "mode": tc.mode, "run_at": tc.run_at,
                            "max_watchlist": tc.max_watchlist, "api_daily_budget": int(tc.api_daily_budget),
                            "planner": tc.planner, "max_queries": int(tc.max_queries)},
               "quota": trends.quota_status(self.cfg),
               "backups": len(trends.list_backups(self.cfg)), "playbook_current": None}
        if prop:
            out["playbook_current"] = trends.read_playbook(self.cfg)
        self._json(out)

    def _post_trends(self, route, payload):
        from . import trends
        try:
            if route == "/api/trends/run":
                if not trends.start_background(self.cfg, self.store):
                    return self._err(409, "a trend run is already in progress")
                return self._json({"ok": True, "message": "trend radar started; this takes about a minute", "running": True})
            if route == "/api/trends/proposal":
                action = payload.get("action")
                if action == "apply":
                    r = trends.apply_proposal(self.cfg)
                    return self._json({"ok": True, "message": "playbook updated, live now", "latest": r})
                if action == "discard":
                    r = trends.discard_proposal(self.cfg)
                    return self._json({"ok": True, "message": "proposal discarded", "latest": r})
                return self._err(400, "action must be apply or discard")
            if route == "/api/trends/revert":
                r = trends.revert(self.cfg)
                return self._json({"ok": True, "message": f"playbook restored from {r['restored']}", **r})
            if route == "/api/trends/watch":
                if isinstance(payload.get("add"), str):
                    row = trends.add_watch(self.cfg, payload["add"])
                    return self._json({"ok": True, "message": "added to the watchlist", "row": row,
                                       "watchlist": trends.load_watchlist(self.cfg)})
                if isinstance(payload.get("remove"), str):
                    trends.remove_watch(self.cfg, payload["remove"])
                    return self._json({"ok": True, "message": "removed from the watchlist",
                                       "watchlist": trends.load_watchlist(self.cfg)})
                return self._err(400, "give add or remove")
        except trends.TrendBusy as e:
            return self._err(409, str(e))
        except ValueError as e:
            return self._err(400, str(e))
        except OSError as e:
            return self._err(500, f"could not save: {e.__class__.__name__}")
        self._err(404, "not found")

    # past streams (clipper/vod.py, built separately: imported lazily)
    @staticmethod
    def _vod_module():
        try:
            from . import vod
            for fn in ("submit", "list_jobs", "cancel"):
                if not hasattr(vod, fn):
                    return None
            return vod
        except ImportError:
            return None

    @staticmethod
    def _plain(o):
        if isinstance(o, dict):
            return o
        try:
            import dataclasses
            if dataclasses.is_dataclass(o):
                return dataclasses.asdict(o)
        except Exception:  # noqa: BLE001
            pass
        return {k: v for k, v in getattr(o, "__dict__", {}).items() if not k.startswith("_")}

    def _get_vod(self):
        vod = self._vod_module()
        if vod is None:
            return self._json({"ok": True, "available": False, "jobs": [],
                               "message": "Past-stream clipping not installed yet"})
        try:
            jobs = [self._plain(j) for j in (vod.list_jobs(self.cfg) or [])]
        except Exception as e:  # noqa: BLE001
            log.exception("vod.list_jobs failed")
            return self._err(500, f"could not list jobs: {e.__class__.__name__}: {e}")
        self._json({"ok": True, "available": True, "jobs": jobs})

    @staticmethod
    def _clean_hms(v, label):
        if v is None or (isinstance(v, str) and not v.strip()):
            return None
        s = str(v).strip()
        if not re.fullmatch(r"\d{1,3}(:[0-5]?\d){0,2}", s):
            raise ValueError(f"{label} must look like hh:mm:ss (or mm:ss, or seconds)")
        parts = [int(x) for x in s.split(":")]
        sec = 0
        for x in parts:
            sec = sec * 60 + x
        return f"{sec // 3600:02d}:{sec % 3600 // 60:02d}:{sec % 60:02d}", sec

    def _post_vod(self, payload):
        vod = self._vod_module()
        if vod is None:
            return self._err(501, "Past-stream clipping not installed yet")
        try:
            url = payload.get("url")
            if not isinstance(url, str):
                raise ValueError("paste the link of the past stream")
            url = url.strip()
            from urllib.parse import urlparse
            u = urlparse(url)
            host = (u.hostname or "").lower()
            if u.scheme not in ("http", "https") or not any(host == h or host.endswith("." + h) for h in VOD_HOSTS):
                raise ValueError("paste a YouTube video, Twitch VOD or Kick video link (http or https)")
            if len(url) > 400:
                raise ValueError("link is too long")
            f = C.clean_stream_fields({k: payload[k] for k in ("name", "lang", "niche") if k in payload and payload[k] not in (None, "")})
            if f.get("niche") and not niches.exists(self.cfg, f["niche"]):
                raise ValueError(f"unknown niche '{f['niche'][:40]}'")
            st, en = self._clean_hms(payload.get("start"), "start"), self._clean_hms(payload.get("end"), "end")
            if st and en and st[1] >= en[1]:
                raise ValueError("end must be after start")
            mc = payload.get("max_clips", 10)
            if mc in (None, ""):
                mc = 10
            if isinstance(mc, bool) or not isinstance(mc, (int, float)) or int(mc) != mc or not 1 <= mc <= 50:
                raise ValueError("max clips must be a whole number from 1 to 50")
        except ValueError as e:
            return self._err(400, str(e))
        try:
            res = vod.submit(self.cfg, url, name=f.get("name"), lang=f.get("lang", "en"),
                             start=st[0] if st else None, end=en[0] if en else None, max_clips=int(mc),
                             niche=f.get("niche"))
        except ValueError as e:
            return self._err(400, str(e))
        except Exception as e:  # noqa: BLE001
            log.exception("vod.submit failed")
            return self._err(500, f"could not queue the job: {e.__class__.__name__}: {e}")
        job = self._plain(res) if isinstance(res, (dict,)) or hasattr(res, "__dict__") else {"id": res}
        running = self._watcher()["running"]
        self._json({"ok": True, "job": job,
                    "message": "Queued. The running clipper will pick it up." if running
                    else "Queued. Start the clipper (python -m clipper start) to process it."})

    def _post_vod_cancel(self, job_id):
        vod = self._vod_module()
        if vod is None:
            return self._err(501, "Past-stream clipping not installed yet")
        if not JOB_ID_RE.match(job_id):
            return self._err(400, "bad job id")
        try:
            res = vod.cancel(self.cfg, job_id)
        except (KeyError, ValueError) as e:
            return self._err(404, f"no such job ({e})")
        except Exception as e:  # noqa: BLE001
            log.exception("vod.cancel failed")
            return self._err(500, f"could not cancel: {e.__class__.__name__}: {e}")
        self._json({"ok": True, "id": job_id, "result": res if isinstance(res, (bool, str, int, type(None))) else str(res)})

    def _do_export(self):
        paths = export.export_clips(self.cfg, self.store, None)
        folder = str(paths[0].parent) if paths else str(export.default_dest())
        self._json({"ok": True, "count": len(paths), "folder": folder})

    def _do_save(self, clip, payload):
        try:
            title, desc = _clean_text(payload, clip)
        except ValueError as e:
            return self._err(400, str(e))
        save_text(self.store, clip["id"], title, desc)
        self._json({"ok": True, "id": clip["id"], "title": title})

    def _do_reject(self, clip, payload):
        if clip["status"] not in ("pending", "failed"):
            return self._err(409, f"cannot reject a {clip['status']} clip")
        self.store.set_status(clip["id"], "rejected")
        self._json({"ok": True, "id": clip["id"], "status": "rejected"})

    def _do_restore(self, clip, payload):
        if clip["status"] not in ("rejected", "failed"):
            return self._err(409, f"cannot restore a {clip['status']} clip")
        self.store.set_status(clip["id"], "pending")
        self._json({"ok": True, "id": clip["id"], "status": "pending"})

    def _do_post_ig(self, clip, payload):
        """Compatibility alias: post to the first Instagram account (async; the page follows ig_status)."""
        review_accounts.legacy_post_ig(self, clip, payload, save_text, _clean_text)

    def _do_post(self, clip, payload):
        """Compatibility alias: post to the clip's YouTube account (waits for the upload, like it always did)."""
        review_accounts.legacy_post(self, clip, payload, save_text, _clean_text, POSTABLE)

    def _do_post_to(self, clip, payload):
        review_accounts.post_to(self, clip, payload, save_text, _clean_text)


class ReviewServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, addr, cfg, store, ui_key: str | None = None):
        super().__init__(addr, Handler)
        self.cfg = cfg
        self.store = store
        self.ui_key = ui_key or load_ui_key(cfg)
        self.stamp = C.override_stamp()

    def _watcher_running(self) -> bool:
        try:
            st = json.loads((Path(self.cfg.data_dir) / "status.json").read_text(encoding="utf-8"))
            return time.time() - float(st.get("updated", 0) or 0) < 60
        except (OSError, ValueError):
            return False

    def handle_error(self, request, client_address):
        # Browsers drop video connections all the time (seeking, scrolling past a player): not an error.
        import sys
        if isinstance(sys.exc_info()[1], (ConnectionResetError, BrokenPipeError, ConnectionAbortedError)):
            return
        super().handle_error(request, client_address)


def make_server(cfg, port: int = 8765, rotate_key: bool = False) -> ReviewServer:
    """Build (but do not start) the server; bound to 127.0.0.1 only. port=0 picks a free port."""
    store = Store(cfg.db_path)
    try:
        accounts.migrate_if_needed(cfg, store)
    except Exception:  # noqa: BLE001
        log.exception("accounts migration failed (the page still opens)")
    return ReviewServer(("127.0.0.1", port), cfg, store, load_ui_key(cfg, rotate=rotate_key))


def serve(cfg, port: int = 8765, open_browser: bool = True, rotate_key: bool = False) -> int:
    srv = make_server(cfg, port, rotate_key=rotate_key)
    if not srv._watcher_running():
        try:   # no watcher: nothing else owns 'posting' rows, so interrupted ones can be freed
            srv.store.reset_stuck_posts()
        except Exception:  # noqa: BLE001
            pass
    url = f"http://127.0.0.1:{srv.server_address[1]}/?key={srv.ui_key}"
    print(f"Operator Clipper review page: {url}  (Ctrl+C to stop)")
    print("Open exactly this link (it holds your access key). The key is stored in data/ui_key.")
    if open_browser:
        try:
            webbrowser.open(url)
        except Exception:  # noqa: BLE001
            pass
    try:
        srv.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        print("\nstopping review server")
    finally:
        srv.server_close()
    return 0


PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Operator Clipper</title>
<script>try{const t=localStorage.getItem("reviewTheme");if(t==="light"||t==="dark")document.documentElement.dataset.theme=t}catch(e){}</script>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,600;12..96,700&family=Instrument+Sans:wght@400;500;600&display=swap">
<style>
/* Night shift (dark) is the base; Day shift (light) follows the system or the toggle. */
:root{color-scheme:dark;
 --bg:#0c0f1d;--panel:#141a2d;--sunk:#0f1324;--field:#0e1222;--chip:#1e2540;--btn:#212945;--btn-ink:#e8eaf3;
 --line:#252d4a;--line2:#1b2239;--txt:#e9ebf4;--dim:#959cb6;
 --acc:#ffb547;--acc-ink:#1d1300;--acc-text:#ffc56e;--acc-bg:#2c2516;
 --ok:#3fcf8e;--ok-bg:#11301f;--ok-ink:#86e7b5;--bad:#f06363;--bad-bg:#371f27;--bad-ink:#ffb3b8;
 --warn:#f0b429;--warn-bg:#3d2f0b;--warn-ink:#ffd776;--sel:#1b2340;--vio-bg:#272246;--vio-ink:#cfc2ff;
 --fire:#ff6a2b;--muted-fill:#4a5170;--hdr:#0c0f1dE6;--shadow:0 18px 48px #02040cb3,0 2px 6px #02040c80;
 --radius-sm:7px;--radius:10px;--radius-lg:14px;
 --f-ui:"Instrument Sans",-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;
 --f-disp:"Bricolage Grotesque","Instrument Sans",-apple-system,BlinkMacSystemFont,sans-serif}
:root[data-theme="light"]{color-scheme:light;
 --bg:#eef0f5;--panel:#ffffff;--sunk:#f5f6fa;--field:#ffffff;--chip:#eceef4;--btn:#e8ebf2;--btn-ink:#1a1f33;
 --line:#d8dce7;--line2:#e7eaf1;--txt:#151a2c;--dim:#596079;
 --acc:#f5a623;--acc-ink:#1d1300;--acc-text:#9a5a00;--acc-bg:#fff1d6;
 --ok:#16955c;--ok-bg:#dcf5e8;--ok-ink:#0e6b41;--bad:#d23c3c;--bad-bg:#fde6e7;--bad-ink:#a12a2f;
 --warn:#b97b00;--warn-bg:#fff3cf;--warn-ink:#7a5000;--sel:#e9eefc;--vio-bg:#efeaff;--vio-ink:#5a3fb8;
 --fire:#e2541a;--muted-fill:#6b7188;--hdr:#eef0f5E8;--shadow:0 18px 48px #1a1f3329,0 2px 6px #1a1f331a}
@media (prefers-color-scheme:light){:root:not([data-theme="dark"]){color-scheme:light;
 --bg:#eef0f5;--panel:#ffffff;--sunk:#f5f6fa;--field:#ffffff;--chip:#eceef4;--btn:#e8ebf2;--btn-ink:#1a1f33;
 --line:#d8dce7;--line2:#e7eaf1;--txt:#151a2c;--dim:#596079;
 --acc:#f5a623;--acc-ink:#1d1300;--acc-text:#9a5a00;--acc-bg:#fff1d6;
 --ok:#16955c;--ok-bg:#dcf5e8;--ok-ink:#0e6b41;--bad:#d23c3c;--bad-bg:#fde6e7;--bad-ink:#a12a2f;
 --warn:#b97b00;--warn-bg:#fff3cf;--warn-ink:#7a5000;--sel:#e9eefc;--vio-bg:#efeaff;--vio-ink:#5a3fb8;
 --fire:#e2541a;--muted-fill:#6b7188;--hdr:#eef0f5E8;--shadow:0 18px 48px #1a1f3329,0 2px 6px #1a1f331a}}
*{box-sizing:border-box}
html{background:var(--bg)}
body{margin:0;background:var(--bg);color:var(--txt);font:14px/1.5 var(--f-ui);-webkit-font-smoothing:antialiased}
button,input,select,textarea{font:inherit;color:inherit}
:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
a{color:var(--acc-text)}
/* ---------- header */
body>header{position:sticky;top:0;z-index:5;background:var(--hdr);backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px);border-bottom:1px solid var(--line)}
.hrow{display:flex;align-items:center;gap:8px 22px;flex-wrap:wrap;padding:10px 20px 0;max-width:1560px;margin:0 auto}
.brand{display:flex;align-items:baseline;gap:9px;flex:none;padding-bottom:10px}
.brand .wm{font-family:var(--f-disp);font-weight:700;font-size:19px;letter-spacing:-.01em}
.brand .wm::before{content:"";display:inline-block;width:9px;height:9px;border-radius:50%;background:var(--acc);margin-right:8px;box-shadow:0 0 12px var(--acc);vertical-align:2px}
.brand .bsub{color:var(--dim);font-size:13px}
.tabs{display:flex;gap:2px;flex-wrap:wrap;align-self:flex-end}
.tab{background:none;border:0;border-bottom:2px solid transparent;color:var(--dim);padding:8px 10px 10px;cursor:pointer;font-size:14px;font-weight:500;display:inline-flex;gap:7px;align-items:center}
.tab:hover{color:var(--txt)}
.tab.on{color:var(--txt);border-bottom-color:var(--acc);font-weight:600}
.tab b{font-weight:600;font-size:12px;background:var(--chip);color:var(--dim);border-radius:999px;padding:0 7px;min-width:22px;text-align:center;font-variant-numeric:tabular-nums}
.tab.on b{background:var(--acc-bg);color:var(--acc-text)}
.hact{margin-left:auto;display:flex;gap:8px;align-items:center;flex-wrap:wrap;padding-bottom:10px}
.cap{display:flex;gap:6px;flex-wrap:wrap;color:var(--dim);font-size:12px}
.quota{display:inline-flex;gap:6px;align-items:center;border:1px solid var(--line);border-radius:999px;padding:3px 10px;white-space:nowrap}
.quota b{color:var(--txt);font-weight:600;max-width:160px;overflow:hidden;text-overflow:ellipsis}
.quota .n{font-variant-numeric:tabular-nums}
.quota.off{border-style:dashed}
a.quota{text-decoration:none;color:var(--acc-text);border-color:var(--acc)}
.hbtn{background:var(--panel);border:1px solid var(--line);color:var(--txt);padding:6px 13px;border-radius:999px;cursor:pointer;font-size:13px;font-weight:500;display:inline-flex;align-items:center;gap:6px}
.hbtn:hover{border-color:var(--dim)}
.hbtn.on{background:var(--acc);border-color:var(--acc);color:var(--acc-ink)}
.hbtn:disabled{opacity:.55;cursor:default}
.hbtn.icon{padding:6px;width:32px;height:32px;justify-content:center}
.hbtn.icon svg{width:16px;height:16px}
.tools{display:flex;gap:8px;flex-wrap:wrap;align-items:center;padding:10px 20px;border-top:1px solid var(--line2);max-width:1560px;margin:0 auto}
#q{flex:1 1 240px;min-width:0;background:var(--field);border:1px solid var(--line);border-radius:999px;padding:7px 14px 7px 34px;
 background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='16' height='16' fill='none' stroke='%238a91ab' stroke-width='2' stroke-linecap='round'%3E%3Ccircle cx='7' cy='7' r='5'/%3E%3Cpath d='m11 11 3.5 3.5'/%3E%3C/svg%3E");background-repeat:no-repeat;background-position:12px 50%}
#q:focus{outline:2px solid var(--acc);outline-offset:0;border-color:transparent}
.tools select{background:var(--field);border:1px solid var(--line);border-radius:999px;padding:6px 10px;font-size:13px;max-width:200px;cursor:pointer}
.qf{display:inline-flex;gap:6px;flex-wrap:wrap}
.filt{background:none;border:1px solid var(--line);color:var(--dim);padding:5px 12px;border-radius:999px;cursor:pointer;font-size:13px;font-weight:500}
.filt:hover{color:var(--txt);border-color:var(--dim)}
.filt.on{background:var(--acc-bg);border-color:var(--acc);color:var(--acc-text)}
#shown{color:var(--dim);font-size:12px;font-variant-numeric:tabular-nums;margin-left:auto}
button.clr{background:none;border:0;color:var(--acc-text);cursor:pointer;font-size:12px;padding:0;font-weight:600}
.seg2{display:inline-flex;background:var(--sunk);border:1px solid var(--line);border-radius:999px;padding:2px;flex:none}
.seg2 button{border:0;background:none;color:var(--dim);padding:4px 13px;font-size:13px;font-weight:600;cursor:pointer;border-radius:999px}
.seg2 button.on{background:var(--panel);color:var(--txt);box-shadow:0 1px 3px #0003}
/* ---------- clip list */
main{padding:20px;display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,600px),1fr));gap:18px;max-width:1560px;margin:0 auto}
.card{background:var(--panel);border:1px solid var(--line);border-radius:var(--radius-lg);overflow:hidden;display:grid;grid-template-columns:minmax(160px,200px) 1fr;min-width:0}
.card.banger{border-color:var(--fire)}
.card.sens{border-color:var(--warn)}
.media{background:#000;display:flex;align-items:flex-start;justify-content:center}
.vid{aspect-ratio:9/16;background:#000;width:100%;display:block;object-fit:contain;position:sticky;top:120px}
.novid{aspect-ratio:9/16;width:100%;display:flex;align-items:center;justify-content:center;text-align:center;padding:12px;color:var(--dim);background:var(--sunk);font-size:13px}
.body{padding:14px 16px;display:flex;flex-direction:column;gap:10px;min-width:0}
.top{display:flex;gap:12px;align-items:flex-start;justify-content:space-between}
.meta{display:flex;flex-wrap:wrap;gap:3px 12px;color:var(--dim);font-size:12.5px;align-items:center;min-width:0}
.meta .who{color:var(--txt);font-weight:600;font-size:14px}
.score{flex:none;text-align:right;line-height:1;cursor:help}
.score b{display:block;font-family:var(--f-disp);font-weight:700;font-size:30px;letter-spacing:-.02em;font-variant-numeric:tabular-nums}
.score small{display:block;color:var(--dim);font-size:11.5px;margin-top:4px;white-space:nowrap}
.score i{display:block;height:3px;border-radius:2px;margin:6px 0 0 auto;width:44px;background:var(--chip);overflow:hidden}
.score i::after{content:"";display:block;height:100%;width:var(--w);background:var(--c)}
.tags{display:flex;flex-wrap:wrap;gap:5px}
.chip{background:var(--chip);border-radius:var(--radius-sm);padding:1px 8px;color:var(--txt);font-size:12px}
.fire{background:var(--fire);color:#fff;border-radius:var(--radius-sm);padding:1px 8px;font-weight:600;font-size:12px}
.chip.nichec{background:var(--vio-bg);color:var(--vio-ink)}
.chip.brainc{background:var(--acc-bg);color:var(--acc-text);font-weight:600}
.warnb{background:var(--warn-bg);border:1px solid var(--warn);color:var(--warn-ink);border-radius:var(--radius);padding:7px 10px;font-weight:600;font-size:13px}
.ttl{font-family:var(--f-disp);font-weight:600;font-size:17px;line-height:1.3;overflow-wrap:anywhere}
.tw{position:relative}
input.t{width:100%;background:transparent;border:1px solid transparent;border-radius:var(--radius-sm);padding:4px 6px;margin:0 -7px;width:calc(100% + 14px);font-family:var(--f-disp);font-weight:600;font-size:17px;line-height:1.3;color:var(--txt)}
input.t:hover{border-color:var(--line)}
input.t:focus{outline:0;border-color:var(--acc);background:var(--field)}
.cnt{position:absolute;right:0;top:-16px;font-size:11px;color:var(--dim);opacity:0;transition:opacity .15s}
.tw:focus-within .cnt,.cnt.warn,.cnt.over{opacity:1}.cnt.warn{color:var(--warn)}.cnt.over{color:var(--bad)}
.reason{color:var(--dim);font-size:13px}
.hook{color:var(--txt);font-size:13.5px;opacity:.86}
.hook .k{color:var(--dim)}
.held{color:var(--warn-ink);background:var(--warn-bg);border-radius:var(--radius-sm);padding:4px 8px;font-size:12px;align-self:flex-start}
.err{color:var(--bad-ink);background:var(--bad-bg);border-radius:var(--radius-sm);padding:5px 8px;font-size:12px;word-break:break-word}
.sensech{display:flex;flex-wrap:wrap;gap:5px}
button.sn{border:1px solid var(--line);background:none;color:var(--txt);border-radius:999px;padding:2px 10px 2px 8px;font-size:12px;cursor:pointer;display:inline-flex;gap:5px;align-items:center}
button.sn::before{content:"";width:0;height:0;border-left:6px solid var(--acc);border-top:4px solid transparent;border-bottom:4px solid transparent}
button.sn:hover{border-color:var(--acc);background:var(--acc-bg)}
button.sn .tm{color:var(--dim);font-variant-numeric:tabular-nums}
.more-info{display:flex;flex-direction:column;border-top:1px solid var(--line2)}
.more-info details{border-bottom:1px solid var(--line2)}
.more-info summary{cursor:pointer;list-style:none;padding:8px 0;font-size:13px;color:var(--dim);display:flex;gap:8px;align-items:center}
.more-info summary::-webkit-details-marker{display:none}
.more-info summary::before{content:"";width:6px;height:6px;border-right:1.5px solid currentColor;border-bottom:1.5px solid currentColor;transform:rotate(-45deg);transition:transform .15s;flex:none;margin:0 2px}
.more-info details[open]>summary::before{transform:rotate(45deg)}
.more-info summary:hover{color:var(--txt)}
.more-info summary .s{color:var(--txt);font-size:12.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;min-width:0}
.more-info details>div,.more-info details>textarea{margin-bottom:10px}
.brain{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px 14px}
.bz{display:grid;grid-template-columns:auto 1fr auto;gap:6px;align-items:center;font-size:12px;color:var(--dim);cursor:help;min-width:0}
.bz .bt{height:5px;border-radius:3px;background:var(--chip);overflow:hidden;min-width:18px}
.bz .bt i{display:block;height:100%;border-radius:3px}
.bz b{color:var(--txt);font-weight:600;font-variant-numeric:tabular-nums;min-width:1.6em;text-align:right}
textarea{width:100%;background:var(--field);border:1px solid var(--line);border-radius:var(--radius);padding:9px 10px;min-height:110px;resize:vertical;line-height:1.45}
textarea:focus{outline:2px solid var(--acc);outline-offset:0;border-color:transparent}
.pchips{display:flex;flex-wrap:wrap;gap:6px}
.links{display:flex;flex-direction:column;gap:6px;background:var(--ok-bg);border-radius:var(--radius);padding:8px}
.lk{display:grid;grid-template-columns:auto minmax(0,auto) minmax(0,1fr) auto;gap:8px;align-items:center;font-size:12.5px;min-width:0}
.lk .pb{font-size:11px;font-weight:600;color:#fff;border-radius:var(--radius-sm);padding:1px 7px;background:var(--muted-fill)}
.lk .pb.youtube{background:#d33}.lk .pb.instagram{background:#833ab4}
.lk .ln{color:var(--ok-ink);font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:140px}
.lk .u{color:var(--txt);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;min-width:0;font-variant-numeric:tabular-nums}
button.cpy{border:1px solid var(--line);background:var(--panel);color:var(--txt);border-radius:999px;padding:3px 12px;font-size:12px;font-weight:600;cursor:pointer}
button.cpy:hover{border-color:var(--ok)}button.cpy.done{background:var(--ok);border-color:var(--ok);color:#fff}
button.cpy.all{align-self:flex-start;background:none;border-color:transparent;color:var(--ok-ink);padding:2px 4px;text-decoration:underline;text-underline-offset:3px}
.pchip{display:inline-flex;align-items:center;gap:5px;background:var(--chip);border-radius:999px;padding:2px 10px;color:var(--txt);font-size:12px;text-decoration:none;max-width:100%}
.pchip.ok{background:var(--ok-bg);color:var(--ok-ink)}.pchip.bad{background:var(--bad-bg);color:var(--bad-ink);cursor:help}.pchip.wait{background:var(--warn-bg);color:var(--warn-ink)}
.pchip .pn{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:160px}
.spin{display:inline-block;width:10px;height:10px;border:2px solid currentColor;border-right-color:transparent;border-radius:50%;animation:spn .8s linear infinite}
@keyframes spn{to{transform:rotate(360deg)}}
.row{display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin-top:auto;padding-top:2px}
button.b,a.lnk{border:1px solid transparent;border-radius:var(--radius);padding:8px 12px;font-weight:600;font-size:13.5px;cursor:pointer;color:var(--btn-ink);background:var(--btn);text-decoration:none;text-align:center;line-height:1.3}
button.b:hover,a.lnk:hover{border-color:var(--line)}
button.post{background:var(--acc);color:var(--acc-ink)}
button.post:hover{filter:brightness(1.06);border-color:transparent}
button.rej{background:none;color:var(--bad-ink);border-color:var(--line);margin-left:auto}
button.rej:hover{background:var(--bad-bg);border-color:var(--bad-bg)}
button.ig{background:linear-gradient(45deg,#f09433,#dc2743,#833ab4);color:#fff}
button.b.save{background:none;border-color:var(--line);color:var(--dim)}
.card.dirty button.b.save{background:var(--acc-bg);border-color:var(--acc);color:var(--acc-text)}
button.b:disabled{opacity:.5;cursor:default}
/* ---------- first-run "Get set up" card */
#setup{max-width:1560px;margin:16px auto 0;padding:0 20px}
#setup[hidden],body.cp #setup,body.feed #setup{display:none}
#setup .su{background:var(--panel);border:1px solid var(--line);border-radius:var(--radius-lg);padding:18px 20px}
#setup .su-h{display:flex;align-items:baseline;gap:10px;flex-wrap:wrap;margin:0 0 4px}
#setup .su-h h2{margin:0;font-family:var(--f-disp);font-size:20px;font-weight:650;color:var(--txt)}
#setup .su-h span{color:var(--dim);font-size:13px}
#setup .su-d{margin:0 0 12px;color:var(--dim);font-size:13px}
#setup ol{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:10px}
#setup li{display:flex;gap:12px;align-items:flex-start;background:var(--sunk);border:1px solid var(--line2);border-radius:var(--radius);padding:12px 14px}
#setup li.done{background:var(--ok-bg);border-color:transparent}
#setup .su-n{flex:none;width:26px;height:26px;border-radius:50%;display:grid;place-items:center;font-weight:700;font-size:13px;background:var(--acc-bg);color:var(--acc-text);border:1px solid var(--acc)}
#setup li.done .su-n{background:var(--ok);color:var(--ok-bg);border-color:var(--ok)}
#setup .su-t{font-weight:600;color:var(--txt);font-size:14px}
#setup li.done .su-t{color:var(--ok-ink)}
#setup .su-s{color:var(--dim);font-size:12.5px;margin-top:2px}
#setup li.done .su-s{color:var(--ok-ink)}
#setup a.su-go{display:inline-block;margin-top:8px;background:var(--acc);color:var(--acc-ink);text-decoration:none;font-weight:600;font-size:13px;border-radius:999px;padding:5px 14px}
#setup a.su-go:hover{filter:brightness(1.06)}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}
.empty{grid-column:1/-1;text-align:center;color:var(--dim);padding:80px 0;font-size:15px}
.more{grid-column:1/-1;justify-self:center;background:var(--panel);border:1px solid var(--line);color:var(--txt);border-radius:999px;padding:9px 22px;cursor:pointer;font-weight:600}
mark{background:var(--acc);color:var(--acc-ink);border-radius:3px;padding:0 1px}
#toast{position:fixed;bottom:20px;left:50%;transform:translateX(-50%);background:var(--txt);color:var(--bg);padding:10px 16px;border-radius:var(--radius);display:none;max-width:90vw;z-index:30;box-shadow:var(--shadow);font-weight:500}
#toast.bad{background:var(--bad);color:#fff}
/* ---------- post picker */
#pop{position:fixed;z-index:20;width:min(360px,calc(100vw - 24px));max-height:min(70vh,560px);overflow:auto;background:var(--panel);border:1px solid var(--line);border-radius:var(--radius-lg);box-shadow:var(--shadow);padding:14px;display:none;flex-direction:column;gap:10px}
#pop.on{display:flex}
#pop h3{margin:0;font-family:var(--f-disp);font-size:16px;font-weight:600}
#pop .pt{color:var(--dim);font-size:12px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.prow{display:flex;gap:10px;align-items:flex-start;padding:8px 0;border-top:1px solid var(--line2)}
.prow input{width:18px;height:18px;margin-top:2px;accent-color:var(--acc);flex:none}
.prow .pi{display:flex;flex-direction:column;gap:2px;min-width:0;flex:1}
.prow .pl{display:flex;gap:6px;align-items:center;flex-wrap:wrap;cursor:pointer}
.prow .pb{font-size:11px;font-weight:600;color:#fff;border-radius:var(--radius-sm);padding:1px 6px;background:var(--muted-fill)}
.prow .pb.youtube{background:#d33}.prow .pb.instagram{background:#833ab4}
.prow .ph{font-size:12px;color:var(--dim)}.prow .pe{font-size:12px;color:var(--bad-ink);word-break:break-word}
#pop .row{margin-top:4px}
@media(max-width:560px){#pop{left:12px!important;right:12px;bottom:12px;top:auto!important;width:auto}}
/* ---------- small screens */
@media(max-width:900px){.hact{margin-left:0;width:100%;padding-bottom:8px}.cap{order:2;width:100%}}
@media(max-width:640px){
 body>header{position:relative}
 .cap{flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none}.cap::-webkit-scrollbar{display:none}
 .hrow{padding:10px 14px 0;gap:4px 14px}.brand{padding-bottom:4px}.tabs{overflow-x:auto;flex-wrap:nowrap;width:100%;scrollbar-width:none}.tabs::-webkit-scrollbar{display:none}
 .tab{padding:8px 8px 9px;white-space:nowrap}
 .tools{padding:8px 14px}#q{flex-basis:100%}.tools select{flex:1 1 40%;max-width:none;min-width:0}
 main{padding:12px;gap:14px}
 .card{grid-template-columns:1fr}
 .media{max-height:72vh}.vid{position:static;max-height:72vh;width:auto;max-width:100%}
 .brain{grid-template-columns:repeat(2,minmax(0,1fr))}
 .lk{grid-template-columns:auto minmax(0,1fr) auto}.lk .ln{display:none}
 button.rej{margin-left:0}
 .row>*{flex:1 1 auto}
}
/* feed slides reuse .card: keep their own flex layout */
@media(min-width:821px){#list.feed .slide{display:flex}}
.slide .vid{position:static}
@media(max-width:820px){.slide .ov{color:var(--txt);--txt:#eef0f6;--dim:#b9bfd0;--chip:#ffffff22;--line:#ffffff2a;--line2:#ffffff1a;--btn:#ffffff24;--btn-ink:#eef0f6;--acc-text:#ffc56e;--acc-bg:#ffb54733;--bad-ink:#ffb3b8;--bad-bg:#f0636333;--vio-bg:#cfc2ff2e;--vio-ink:#d9ceff;--ok-ink:#86e7b5;--ok-bg:#3fcf8e2e;--warn-ink:#ffd776;--warn-bg:#f0b42933}}
@media (prefers-reduced-motion:reduce){*{transition:none!important;scroll-behavior:auto!important}.spin{animation-duration:2.4s}}
</style></head><body>
<header>
<div class="hrow">
<div class="brand"><span class="wm">Operator Clipper</span><span class="bsub">Clip review</span></div>
<nav class="tabs" id="tabs" aria-label="Clip status"></nav>
<div class="hact"><div class="cap" id="cap"></div><button class="hbtn" id="ex">Export ready clips</button><button class="hbtn icon" id="theme" type="button"></button></div>
</div>
<div class="tools"><span class="seg2" id="vseg" role="group" aria-label="View"><button type="button" data-view="grid">Grid</button><button type="button" data-view="feed">Feed</button></span>
<input id="q" type="search" placeholder="Search titles, streamers, hooks…" autocomplete="off" aria-label="Search clips">
<select id="who" title="Streamer" aria-label="Streamer"><option value="">All streamers</option></select>
<select id="plat" title="Platform" aria-label="Platform"><option value="">All platforms</option></select>
<select id="nich" title="Niche" aria-label="Niche"><option value="">All niches</option></select>
<select id="sort" title="Sort" aria-label="Sort"><option value="best">Best first</option><option value="brain">Brain score</option><option value="new">Newest</option><option value="score">AI score</option></select>
<span class="qf"><button class="filt" id="fb" aria-pressed="false">Bangers</button><button class="filt" id="fs" aria-pressed="false">Stars</button><button class="filt" id="fr" aria-pressed="false">Needs review</button></span>
<span id="shown"></span><button class="clr" id="clr" hidden>Clear filters</button></div>
</header>
<div id="setup" hidden></div>
<main id="list"></main>
<div id="toast" role="status" aria-live="polite"></div>
<div id="pop" role="dialog" aria-label="Post to accounts"></div>
<script>
const TABS=[["pending","Up next"],["uploaded","Posted"],["rejected","Low score"],["skipped","AI skipped"],["failed","Failed"]];
let cur=(location.hash||"#pending").slice(1);if(!TABS.some(t=>t[0]===cur))cur="pending";
let counts={},lastSig="",busy=false,onlyB=false,onlyS=false,onlyR=false,chans=[],accts=[],igOn=false,igInfo={},igPrev={},postPrev={},clips=[],q="",who="",plat="",sortBy="best",showN=48;
let nicheF="",feedSort="brain",view="grid",nicheNames={};
const PAGE_N=48;
try{const f=JSON.parse(localStorage.getItem("reviewFilters")||"{}");who=f.who||"";plat=f.plat||"";sortBy=f.sortBy||"best";nicheF=f.nicheF||"";feedSort=["brain","score","new"].includes(f.feedSort)?f.feedSort:"brain";view=f.view==="feed"?"feed":"grid"}catch(e){}
function saveF(){try{localStorage.setItem("reviewFilters",JSON.stringify({who,plat,sortBy,nicheF,feedSort,view}))}catch(e){}}
const $=s=>document.querySelector(s);
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
function ago(s){s=Math.max(0,s);if(s<60)return Math.floor(s)+" s ago";if(s<3600)return Math.floor(s/60)+" min ago";
 if(s<86400)return (s/3600).toFixed(1).replace(/\.0$/,"")+" h ago";return Math.floor(s/86400)+" d ago"}
function toast(m,bad){const t=$("#toast");t.textContent=m;t.className=bad?"bad":"";t.style.display="block";clearTimeout(toast.h);toast.h=setTimeout(()=>t.style.display="none",bad?9000:3500)}
async function api(path,body){
 const r=await fetch(path,{method:"POST",headers:{"X-Review":"1","Content-Type":"application/json"},body:JSON.stringify(body||{})});
 let j={};try{j=await r.json()}catch(e){}
 if(!r.ok||j.ok===false)throw new Error(j.error||("HTTP "+r.status));return j}
let wmInfo={};
function head(d){counts=d.counts||{};wmInfo=d.watermark||{};
 $("#tabs").innerHTML=TABS.map(([k,l])=>`<button class="tab ${k===cur?"on":""}" data-k="${k}">${l}<b>${counts[k]||0}</b></button>`).join("");
 chans=d.channels||[];accts=d.accounts||[];igInfo=d.ig||{};igOn=!!igInfo.connected;
 const q1=(name,n,cap,tip)=>`<span class="quota" title="${esc(tip)}"><b>${esc(name)}</b><span class="n">${n} of ${cap}</span></span>`;
 const yt=chans.length?chans.map(c=>q1(c.title,c.today,c.cap,"Uploads today on "+c.title)).join(""):q1("Uploads",d.uploads_today,d.cap,"Uploads today");
 const wm=wmInfo.on?`<a class="quota" href="#settings/watermark" title="Posted clips get each account's watermark">Watermark on</a>`:"";
 const ig=igOn?q1("Instagram"+(igInfo.username?" @"+igInfo.username:""),igInfo.today,igInfo.cap,"Instagram posts today"):`<span class="quota off" title="Connect it in Settings, Accounts">Instagram not connected</span>`;
 $("#cap").innerHTML=yt+ig+wm}
$("#tabs").onclick=e=>{const b=e.target.closest(".tab");if(!b)return;cur=b.dataset.k;location.hash=cur;lastSig="";showN=PAGE_N;load(true)};
function cnt(el){const n=el.value.length,c=el.parentElement.querySelector(".cnt");c.textContent=n+" / 100";c.className="cnt"+(n>100?" over":n>70?" warn":"")}
const BRAIN=[["scroll_stop","Hook","Does the first second or two make a stranger stop scrolling?"],["emotion","Emotion","How big is the feeling at the peak: laughter, shock, rage, awe?"],
 ["surprise","Surprise","Does it break what the viewer expected?"],["humor","Humor","Is it actually funny, not just loud?"],
 ["clarity","Clarity","Would someone with no context understand what is happening?"],["payoff","Payoff","Does the clip land and end satisfyingly?"],
 ["talkability","Talk","Would people argue or comment about it?"],["shareability","Share","Would a viewer send it to a friend?"],["rewatch","Rewatch","Would a viewer watch it a second time?"]];
const mmss=t=>{t=Math.max(0,Math.round(Number(t)||0));return Math.floor(t/60)+":"+String(t%60).padStart(2,"0")};
const bcol=v=>"hsl("+Math.round(Math.max(0,Math.min(10,v))*12)+",68%,48%)";
function brainHtml(c){const b=c.brain;if(!b||typeof b!=="object")return "";
 const cells=BRAIN.filter(([k])=>b[k]!=null&&isFinite(Number(b[k]))).map(([k,l,tip])=>{const v=Math.max(0,Math.min(10,Number(b[k])));
  return `<div class="bz" title="${esc(l+": "+tip+" (0 to 10)")}"><span>${esc(l)}</span><span class="bt"><i style="width:${v*10}%;background:${bcol(v)}"></i></span><b>${v%1?v.toFixed(1):v}</b></div>`});
 return cells.length?`<div class="brain" aria-label="Brain scores">${cells.join("")}</div>`:""}
function sensesHtml(c){const w=c.senses&&Array.isArray(c.senses.why)?c.senses.why.slice(0,4):[];if(!w.length)return "";
 return `<div class="sensech">${w.map(x=>`<button type="button" class="sn" data-t="${Number(x.t)||0}" title="Play from ${esc(mmss(x.t))}"><span class="tm">${esc(mmss(x.t))}</span>${esc(x.label)}</button>`).join("")}</div>`}
const nName=id=>nicheNames[id]||id;
function brainTop(c){const b=c.brain;if(!b||typeof b!=="object")return "";
 return BRAIN.filter(([k])=>b[k]!=null&&isFinite(Number(b[k]))).map(([k,l])=>[l,Number(b[k])]).sort((x,y)=>y[1]-x[1]).slice(0,3)
  .map(([l,v])=>l+" "+(v%1?v.toFixed(1):v)).join(", ")}
function scoreHtml(c){const br=c.brain_score!=null&&isFinite(Number(c.brain_score)),ai=c.score!=null?Number(c.score).toFixed(1):"?";
 const v=br?Number(c.brain_score):Number(c.score)||0;
 const tip=br?"Brain score: the panel-of-viewers average, 0 to 10. AI score: the clip judge's overall score.":"AI score: the clip judge's overall score, 0 to 10.";
 return `<div class="score" title="${esc(tip)}"><b>${v.toFixed(1)}</b><small>${br?"Brain score":"AI score"}</small>${br?`<small>AI ${ai}</small>`:""}<i style="--w:${Math.max(0,Math.min(10,v))*10}%;--c:${bcol(v)}"></i></div>`}
function brainBadges(c){return (c.brain_score!=null?`<span class="chip brainc" title="Brain score: the panel-of-viewers average, 0 to 10">brain ${Number(c.brain_score).toFixed(1)}</span>`:"")
 +(c.niche?`<span class="chip nichec" title="Niche pack this clip was cut with">${esc(nName(c.niche))}</span>`:"")}
const PLAT={youtube:"YouTube",instagram:"Instagram"};
const shortUrl=u=>String(u||"").replace(/^https?:\/\/(www\.)?/,"").replace(/\/$/,"");
function postLinks(c){
 let ls=(c.posts||[]).filter(p=>p.status==="posted"&&p.url).map(p=>({plat:p.platform,name:p.account_name||p.account_id,url:p.url}));
 if(!(c.posts||[]).length){if(c.status==="uploaded"&&c.url)ls.push({plat:"youtube",name:"YouTube",url:c.url});
  if(c.ig_status==="posted"&&c.ig_url)ls.push({plat:"instagram",name:"Instagram",url:c.ig_url})}
 if(!ls.length)return "";
 const rows=ls.map(l=>`<div class="lk"><span class="pb ${esc(l.plat)}">${esc(PLAT[l.plat]||l.plat)}</span><span class="ln" title="${esc(l.name)}">${esc(l.name)}</span>`
  +`<a class="u" href="${esc(l.url)}" target="_blank" rel="noopener" title="Open the post">${esc(shortUrl(l.url))}</a>`
  +`<button type="button" class="cpy" data-copy="${esc(l.url)}" aria-label="Copy ${esc(PLAT[l.plat]||l.plat)} link">Copy</button></div>`).join("");
 const all=ls.length>1?`<button type="button" class="cpy all" data-copy="${esc(ls.map(l=>l.url).join("\n"))}">Copy all links</button>`:"";
 return `<div class="links" aria-label="Posted links">${rows}${all}</div>`}
function postChips(c){
 const ps=(c.posts||[]).filter(p=>!(p.status==="posted"&&p.url));
 if(!ps.length){ // clips posted before accounts existed: fall back to the old fields
  if((c.posts||[]).length)return "";
  return (c.ig_error&&c.ig_status!=="posted"?`<div class="err">Instagram: ${esc(c.ig_error)}</div>`:"")}
 return `<div class="pchips">`+ps.map(p=>{const n=`<span class="pn">${esc(p.account_name||p.account_id)}</span>`;
  if(p.status==="posted")return p.url?`<a class="pchip ok" href="${esc(p.url)}" target="_blank" rel="noopener" title="Open the post">${n} ✓</a>`:`<span class="pchip ok">${n} ✓</span>`;
  if(p.status==="posting")return `<span class="pchip wait">${n} <span class="spin"></span> posting…${c.ig_status==="posting"&&c.ig_progress&&p.platform==="instagram"?" "+esc(c.ig_progress):""}</span>`;
  if(p.status==="queued")return `<span class="pchip wait">${n} queued</span>`;
  if(p.status==="failed")return `<span class="pchip bad" title="${esc(p.error||"failed")}">${n} failed</span>`;
  return `<span class="pchip">${n} ${esc(p.status)}</span>`}).join("")+`</div>`}
function card(c){
 const can=["pending","rejected","failed"].includes(c.status), vid=c.status!=="skipped";
 const base="/media/"+encodeURIComponent(c.id);
 const player=vid?`<video class="vid" controls preload="none" playsinline poster="${base}/thumb.jpg" src="${base}/clip.mp4"></video>`:`<div class="novid">The AI skipped this one, so no video was cut.</div>`;
 const title=can?`<div class="tw"><input class="t" maxlength="100" value="${esc(c.title)}" aria-label="Title"><div class="cnt"></div></div>`:`<div class="ttl">${hl(c.title)}</div>`;
 const btns=[];
 if(vid&&c.status!=="uploading")btns.push(`<button class="b post" data-a="postto">Post to…</button>`);
 if(can)btns.push(`<button class="b save" data-a="save" title="Save title and description">Save</button>`);
 if(vid)btns.push(`<button class="b" data-a="copycap">Copy caption</button><a class="lnk" href="${base}/download" download>Download</a>`);
 if(c.status==="rejected"||c.status==="failed")btns.push(`<button class="b" data-a="restore">Restore to queue</button>`);
 if(c.status==="pending"||c.status==="failed")btns.push(`<button class="b rej" data-a="reject">Reject</button>`);
 const top=brainTop(c),bh=brainHtml(c);
 const tags=[c.banger?`<span class="fire">🔥 Banger</span>`:"",c.niche?`<span class="chip nichec" title="Niche pack this clip was cut with">${esc(nName(c.niche))}</span>`:"",
  c.event?`<span class="chip">${esc(c.event)}</span>`:"",c.theme&&c.theme!=="other"?`<span class="chip">${esc(c.theme)}</span>`:""].join("");
 const more=[bh?`<details><summary>Why it scored${top?` <span class="s">${esc(top)}</span>`:""}</summary>${bh}</details>`:"",
  can?`<details><summary>Description</summary><textarea class="d" aria-label="Description">${esc(c.description||"")}</textarea></details>`:"",
  c.reason?`<details><summary>AI reason</summary><div class="reason">${esc(c.reason)}</div></details>`:""].join("");
 return `<article class="card${c.banger?" banger":""}${c.sensitive?" sens":""}" data-sens="${esc(c.sensitive?(c.sensitive_reason||"flagged"):"")}" data-id="${esc(c.id)}"><div class="media">${player}</div><div class="body">
 <div class="top"><div class="meta"><span class="who">${c.star?"⭐ ":""}${hl(c.display_name||c.channel)}</span><span>${esc(c.platform||"")}</span>${c.game?`<span title="What the stream was playing">${esc(c.game)}</span>`:""}
 <span>${ago(c.age_s)}</span>${c.duration?`<span>${Math.round(c.duration)} s</span>`:""}${c.rank?`<span title="Queue position">#${c.rank}</span>`:""}</div>${scoreHtml(c)}</div>
 ${c.sensitive?`<div class="warnb">Check before posting: ${esc(c.sensitive_reason||"flagged")}</div>`:""}
 ${title}
 ${postLinks(c)}
 ${c.hook?`<div class="hook"><span class="k">${c.premise?"Premise":"Hook"}:</span> ${hl(c.hook)}</div>`:""}
 ${tags?`<div class="tags">${tags}</div>`:""}
 ${sensesHtml(c)}
 ${c.held?`<div class="held">Held: ${esc(c.held)}</div>`:""}
 ${c.error?`<div class="err">${esc(c.error)}</div>`:""}
 ${postChips(c)}
 ${more?`<div class="more-info">${more}</div>`:""}
 <div class="row">${btns.join("")}</div></div></article>`}
async function load(force){
 if(busy)return;
 const r=await fetch("/api/clips?status="+cur);if(!r.ok)return;const d=await r.json();head(d);
 const sig=JSON.stringify(d.clips.map(c=>[c.id,c.status,c.title,c.description,c.held,c.error,c.url,c.rank,c.sensitive,c.yt_channel,c.ig_status,c.ig_progress,c.ig_url,c.ig_error,c.posts,c.eligible_accounts,c.brain_score,c.niche]));
 let anyPosting=false;
 for(const c of d.clips){if(c.ig_status==="posting")anyPosting=true;
  if(!(c.posts||[]).length){ // old clips without account posts keep the old Instagram toasts
   if(igPrev[c.id]==="posting"&&c.ig_status==="posted")toast("Posted to Instagram: "+(c.ig_url||""));
   if(igPrev[c.id]==="posting"&&c.ig_status!=="posted"&&c.ig_status!=="posting")toast("Instagram: "+(c.ig_error||"post did not complete"),true)}
  igPrev[c.id]=c.ig_status;
  for(const p of c.posts||[]){const k=c.id+"|"+p.account_id,was=postPrev[k];
   if(p.status==="posting"||p.status==="queued")anyPosting=true;
   if((was==="posting"||was==="queued")&&p.status==="posted")toast("Posted to "+(p.account_name||p.account_id)+(p.url?": "+p.url:""));
   if((was==="posting"||was==="queued")&&p.status==="failed")toast((p.account_name||p.account_id)+": "+(p.error||"post did not complete"),true);
   postPrev[k]=p.status}}
 clearTimeout(load.h);if(anyPosting)load.h=setTimeout(()=>load(false).catch(()=>{}),3000);
 if(!force&&sig===lastSig)return;
 // do not rebuild while the user is typing or a video is playing
 const ae=document.activeElement,playing=view!=="feed"&&[...document.querySelectorAll("video")].some(v=>!v.paused);
 if(!force&&(playing||(ae&&ae.closest&&ae.closest(".card")&&(ae.tagName==="INPUT"||ae.tagName==="TEXTAREA"||ae.tagName==="SELECT"))))return;
 lastSig=sig;clips=d.clips;render()}
const norm=s=>String(s??"").toLowerCase().normalize("NFKD").replace(/[\u0300-\u036f]/g,"");
function hl(s){s=String(s??"");const words=norm(q).split(/\s+/).filter(w=>w.length>1);if(!words.length)return esc(s);
 const rx=new RegExp("("+words.map(w=>w.replace(/[.*+?^${}()|[\]\\]/g,"\\$&")).join("|")+")","ig");
 return s.split(rx).map((p,i)=>i%2?`<mark>${esc(p)}</mark>`:esc(p)).join("")}
function hay(c){return norm([c.title,c.display_name,c.channel,c.stream_key,c.platform,c.hook,c.description,c.reason,c.sensitive_reason].join(" "))}
function opts(sel,map,allLabel,curVal){const items=[...map.entries()].sort((a,b)=>b[1].n-a[1].n||a[1].label.localeCompare(b[1].label));
 const total=items.reduce((t,[,v])=>t+v.n,0);
 sel.innerHTML=`<option value="">${allLabel} (${total})</option>`+items.map(([k,v])=>`<option value="${esc(k)}"${k===curVal?" selected":""}>${esc(v.label)} (${v.n})</option>`).join("");
 if(curVal&&!map.has(curVal)){sel.insertAdjacentHTML("beforeend",`<option value="${esc(curVal)}" selected>${esc(curVal)} (0)</option>`)}}
function sortList(a,mode){
 if(mode==="new")return [...a].sort((x,y)=>(x.age_s||0)-(y.age_s||0));
 if(mode==="score")return [...a].sort((x,y)=>(y.score??-1)-(x.score??-1));
 if(mode==="brain")return [...a].sort((x,y)=>(y.brain_score??-1)-(x.brain_score??-1)||(y.score??-1)-(x.score??-1));
 return a}
function render(){
 const pm=new Map(),wm=new Map(),nm=new Map();
 for(const c of clips){const k=c.niche||"__none";if(!nm.has(k))nm.set(k,{label:c.niche?nName(c.niche):"No niche",n:0});nm.get(k).n++}
 opts($("#nich"),nm,"All niches",nicheF);
 for(const c of clips){const p=c.platform||"other";if(!pm.has(p))pm.set(p,{label:p,n:0});pm.get(p).n++}
 for(const c of clips){if(plat&&(c.platform||"other")!==plat)continue;const k=c.stream_key||c.channel||"?";
  if(!wm.has(k))wm.set(k,{label:(c.star?"⭐ ":"")+(c.display_name||c.channel||k),n:0});wm.get(k).n++}
 opts($("#plat"),pm,"All platforms",plat);opts($("#who"),wm,"All streamers",who);
 const words=norm(q).split(/\s+/).filter(Boolean);
 let shown=clips.filter(c=>(!onlyB||c.banger)&&(!onlyS||c.star)&&(!onlyR||c.sensitive)
  &&(!plat||(c.platform||"other")===plat)&&(!who||(c.stream_key||c.channel||"?")===who)&&(!nicheF||(c.niche||"__none")===nicheF)
  &&(!words.length||(h=>words.every(w=>h.includes(w)))(hay(c))));
 shown=sortList(shown,view==="feed"?feedSort:sortBy);
 const filtered=words.length||who||plat||nicheF||onlyB||onlyS||onlyR;
 $("#shown").textContent=filtered?`${shown.length} of ${clips.length} clips`:`${clips.length} clips`;
 $("#clr").hidden=!filtered;
 if(typeof feedSync==="function")feedSync(shown,filtered);
 if(view==="feed"&&typeof feedRender==="function"){feedRender(shown,filtered);return}
 const page=shown.slice(0,showN);
 $("#list").innerHTML=page.length?page.map(card).join("")+(shown.length>showN?`<button class="more" id="more">Show more (${shown.length-showN} left)</button>`:"")
  :`<div class="empty">${filtered?"No clips match these filters.":"Nothing here."}</div>`;
 document.querySelectorAll(".card input.t").forEach(cnt);
 if(popId&&!document.querySelector(`.card[data-id="${CSS.escape(popId)}"]`))closePicker()}
let qT;$("#q").addEventListener("input",e=>{clearTimeout(qT);qT=setTimeout(()=>{q=e.target.value;showN=PAGE_N;render()},150)});
$("#who").onchange=e=>{who=e.target.value;showN=PAGE_N;saveF();render()};
$("#plat").onchange=e=>{plat=e.target.value;who="";showN=PAGE_N;saveF();render()};
$("#nich").onchange=e=>{nicheF=e.target.value;showN=PAGE_N;saveF();render()};
$("#sort").value=sortBy;$("#sort").onchange=e=>{sortBy=e.target.value;showN=PAGE_N;saveF();render()};
function setView(v){view=v==="feed"?"feed":"grid";saveF();document.body.classList.toggle("feed",view==="feed");
 document.querySelectorAll("[data-view]").forEach(b=>b.classList.toggle("on",b.dataset.view===view));
 $("#list").classList.toggle("feed",view==="feed");$("#list").scrollTop=0;if(typeof feedStop==="function"&&view!=="feed")feedStop();lastSig="";render()}
document.addEventListener("click",e=>{const b=e.target.closest("[data-view]");if(b)setView(b.dataset.view)});
fetch("/api/niches").then(r=>r.ok?r.json():null).then(d=>{if(!d||!Array.isArray(d.packs))return;for(const p of d.packs)if(p&&p.id&&p.name)nicheNames[p.id]=String(p.name);render()}).catch(()=>{});
$("#clr").onclick=()=>{q="";who="";plat="";nicheF="";onlyB=onlyS=onlyR=false;$("#q").value="";["#fb","#fs","#fr"].forEach(s=>{$(s).classList.remove("on");$(s).setAttribute("aria-pressed","false")});showN=PAGE_N;saveF();render()};
document.addEventListener("keydown",e=>{if(e.key==="/"&&!["INPUT","TEXTAREA","SELECT"].includes((document.activeElement||{}).tagName)){e.preventDefault();$("#q").focus()}});
$("#fb").onclick=()=>{onlyB=!onlyB;$("#fb").classList.toggle("on",onlyB);$("#fb").setAttribute("aria-pressed",onlyB);showN=PAGE_N;render()};
$("#fs").onclick=()=>{onlyS=!onlyS;$("#fs").classList.toggle("on",onlyS);$("#fs").setAttribute("aria-pressed",onlyS);showN=PAGE_N;render()};
$("#fr").onclick=()=>{onlyR=!onlyR;$("#fr").classList.toggle("on",onlyR);$("#fr").setAttribute("aria-pressed",onlyR);showN=PAGE_N;render()};
$("#ex").onclick=async()=>{const b=$("#ex");b.disabled=true;try{const j=await api("/api/export",{});toast(j.count?`Exported ${j.count} clips to ${j.folder}`:"Nothing ready to export")}catch(err){toast(err.message,true)}finally{b.disabled=false}};
async function copyText(txt,what){
 try{if(!navigator.clipboard||!window.isSecureContext)throw 0;await navigator.clipboard.writeText(txt)}
 catch(e){const ta=document.createElement("textarea");ta.value=txt;ta.style.cssText="position:fixed;top:0;left:0;opacity:.01";document.body.appendChild(ta);ta.focus();ta.select();
  let ok=false;try{ok=document.execCommand("copy")}catch(e2){}ta.remove();if(!ok){window.prompt("Copy the "+what+":",txt);return false}}
 toast(what.charAt(0).toUpperCase()+what.slice(1)+" copied");return true}
async function copyCap(id){
 const j=await (await fetch("/api/clips/"+encodeURIComponent(id)+"/caption")).json();await copyText(j.caption||"","caption")}
document.addEventListener("click",e=>{if(e.target.closest("a.lnk[download]")&&wmInfo.on&&wmInfo.text)toast("Preparing the watermarked download, this can take a few seconds")});
document.addEventListener("click",async e=>{const b=e.target.closest("button.cpy");if(!b)return;
 if(await copyText(b.dataset.copy,b.classList.contains("all")?"links":"link")){const t=b.textContent;b.textContent="Copied";b.classList.add("done");setTimeout(()=>{b.textContent=t;b.classList.remove("done")},1600)}});
$("#list").addEventListener("input",e=>{if(e.target.matches("input.t"))cnt(e.target);const cd=e.target.closest(".card");if(cd&&e.target.matches("input.t,textarea.d"))cd.classList.add("dirty")});
$("#list").addEventListener("click",e=>{const b=e.target.closest("button.sn");if(!b)return;const v=b.closest(".card").querySelector("video");if(!v)return;
 const t=Math.max(0,Number(b.dataset.t)||0);if(!v.getAttribute("src")&&v.dataset.src)v.src=v.dataset.src;
 const go=()=>{try{v.currentTime=t}catch(e){}v.play().catch(()=>{})};
 if(v.readyState>0)go();else{v.addEventListener("loadedmetadata",go,{once:true});v.load()}});
$("#list").addEventListener("click",async e=>{
 if(e.target.id==="more"){showN+=PAGE_N;render();return}
 const b=e.target.closest("button.b");if(!b)return;const card=b.closest(".card"),id=card.dataset.id,a=b.dataset.a;
 const t=card.querySelector("input.t"),d=card.querySelector("textarea.d");
 if(a==="copycap"){try{await copyCap(id)}catch(err){toast(err.message||"Copy failed",true)}return}
 if(a==="postto"){openPicker(b,card);return}
 const body=t?{title:t.value,description:d.value}:{};
 const label=b.textContent,all=card.querySelectorAll("button.b");
 busy=true;all.forEach(x=>x.disabled=true);
 try{await api(`/api/clips/${encodeURIComponent(id)}/${a}`,body);
  toast(a==="save"?"Saved":a==="reject"?"Rejected":"Restored to queue")}
 catch(err){toast(err.message,true)}
 finally{busy=false;b.textContent=label;all.forEach(x=>x.disabled=false);lastSig="";load(true)}});
// ---- "Post to..." picker (one small popover for the whole page; built from the clip's posts and the account list)
let popId="";
function closePicker(){const p=$("#pop");p.classList.remove("on");p.replaceChildren();popId=""}
function openPicker(btn,card){
 const id=card.dataset.id,c=clips.find(x=>x.id===id);if(!c)return;
 const p=$("#pop");if(popId===id){closePicker();return}
 popId=id;p.replaceChildren();
 const mk=(tag,cls,text)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;return e};
 const list=accts.filter(a=>a.enabled&&a.state==="connected");
 const byAcc={};for(const x of c.posts||[])byAcc[x.account_id]=x;
 const elig=new Set(c.eligible_accounts||[]);
 p.append(mk("h3","","Post to…"),mk("div","pt",(card.querySelector("input.t")||{}).value||c.title||""));
 const rows=[],go=mk("button","b post","Post");go.style.flex="none";
 const upd=()=>{const n=rows.filter(r=>r.cb.checked&&!r.cb.disabled).length;go.textContent=n?`Post to ${n} account${n==1?"":"s"}`:"Choose an account";go.disabled=!n};
 if(!list.length){const e=mk("div","ph","No connected accounts yet. ");const a=mk("a","","Add one in Settings > Accounts");a.href="#accounts";a.onclick=()=>closePicker();e.append(a);p.append(e)}
 for(const a of list){const ps=byAcc[a.id],st=ps?ps.status:"";
  const row=mk("div","prow"),cb=mk("input");cb.type="checkbox";cb.id="pk-"+a.id;
  const info=mk("div","pi"),lab=mk("label","pl");lab.htmlFor=cb.id;
  const bd=mk("span","pb "+a.platform,a.platform==="youtube"?"YouTube":a.platform==="instagram"?"Instagram":a.platform);
  lab.append(mk("b","",a.name||a.id),bd);info.append(lab);
  if(st==="posted"){cb.checked=true;cb.disabled=true;const h=mk("div","ph","Already posted ");if(ps.url){const l=mk("a","","view");l.href=ps.url;l.target="_blank";l.rel="noopener";h.append(l)}info.append(h)}
  else if(st==="posting"||st==="queued"){cb.checked=true;cb.disabled=true;info.append(mk("div","ph",st==="queued"?"Queued":"Posting now…"))}
  else if(st==="failed"){lab.append(mk("span","ph","(retry)"));info.append(mk("div","pe",ps.error||"The last attempt failed"))}
  else if(elig.has(a.id))cb.checked=true;
  if(c.status==="pending"&&st!=="posted"&&st!=="posting"&&st!=="queued"&&!elig.has(a.id))info.append(mk("div","ph","Outside this account's auto criteria, so auto would not pick it. You can still post it."));
  cb.onchange=upd;row.append(cb,info);p.append(row);rows.push({a,cb})}
 const out=mk("div");const act=mk("div","row"),cl=mk("button","b","Close");cl.onclick=closePicker;act.append(go,cl);p.append(out,act);upd();
 go.onclick=async()=>{
  const sel=rows.filter(r=>r.cb.checked&&!r.cb.disabled).map(r=>r.a.id);if(!sel.length)return;
  const t=card.querySelector("input.t"),d=card.querySelector("textarea.d");
  if(card.dataset.sens&&!confirm(`This clip was flagged: ${card.dataset.sens}. Have you checked it against the rules of the platforms you chose?`))return;
  if(t&&t.value.length>100){toast("Title is over 100 characters",true);return}
  go.disabled=true;out.replaceChildren();
  const body={accounts:sel};if(t){body.title=t.value;body.description=d?d.value:""}
  try{const j=await api(`/api/clips/${encodeURIComponent(id)}/post-to`,body);
   const nm=x=>(accts.find(a=>a.id===x)||{}).name||x;
   for(const x of j.accepted||[])out.append(mk("div","ph","Started: "+nm(x)));
   for(const r of j.rejected||[])out.append(mk("div","pe",nm(r.account_id)+": "+r.reason));
   toast("Posting started");rows.forEach(r=>{if(sel.includes(r.a.id)&&(j.accepted||[]).includes(r.a.id))r.cb.disabled=true});go.textContent="Started"}
  catch(err){out.append(mk("div","pe",err.message));go.disabled=false}
  lastSig="";load(true)};
 const rb=btn.getBoundingClientRect();if(rb.top<80||rb.bottom>innerHeight-8)btn.scrollIntoView({block:"center"});
 const r=btn.getBoundingClientRect();p.classList.add("on");
 p.style.left=Math.max(12,Math.min(r.left,innerWidth-p.offsetWidth-12))+"px";
 const below=r.bottom+6,top=below+p.offsetHeight>innerHeight-8?r.top-p.offsetHeight-6:below;p.style.top=Math.max(8,Math.min(top,innerHeight-p.offsetHeight-8))+"px"}
document.addEventListener("click",e=>{if(popId&&!e.target.closest("#pop")&&!e.target.closest("button[data-a=postto]"))closePicker()});
document.addEventListener("keydown",e=>{if(e.key==="Escape"&&popId)closePicker()});
document.querySelectorAll("[data-view]").forEach(b=>b.classList.toggle("on",b.dataset.view===view));
document.body.classList.toggle("feed",view==="feed");$("#list").classList.toggle("feed",view==="feed");
const SUN='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4.5"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>';
const MOON='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/></svg>';
const curTheme=()=>document.documentElement.dataset.theme||(matchMedia("(prefers-color-scheme: light)").matches?"light":"dark");
function paintTheme(){const t=curTheme(),nx=t==="dark"?"light":"dark";
 document.querySelectorAll(".themebtn").forEach(b=>{b.innerHTML=t==="dark"?SUN:MOON;b.title="Switch to "+nx+" theme";b.setAttribute("aria-label","Switch to "+nx+" theme")})}
$("#theme").classList.add("themebtn");
(()=>{const fc=$("#fcnt");if(fc){const b=document.createElement("button");b.type="button";b.className="hbtn icon themebtn";b.style.flex="none";fc.after(b)}})();
document.addEventListener("click",e=>{if(!e.target.closest(".themebtn"))return;const nx=curTheme()==="dark"?"light":"dark";
 document.documentElement.dataset.theme=nx;try{localStorage.setItem("reviewTheme",nx)}catch(err){}paintTheme()});
matchMedia("(prefers-color-scheme: light)").addEventListener("change",paintTheme);paintTheme();
(()=>{const h=document.querySelector("body>header"),set=()=>document.documentElement.style.setProperty("--hdr-h",(getComputedStyle(h).position==="sticky"?h.offsetHeight:0)+"px");
 set();if(window.ResizeObserver)new ResizeObserver(set).observe(h);addEventListener("resize",set)})();
const SU_TXT=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
async function loadSetup(){const box=document.getElementById("setup");if(!box)return;
 try{const r=await fetch("/api/setup");if(!r.ok)return;const d=await r.json();
  if(!d||!Array.isArray(d.steps)||d.all_done){box.hidden=true;box.innerHTML="";return}
  box.innerHTML=`<section class="su" aria-labelledby="su-h"><div class="su-h"><h2 id="su-h">Get set up</h2><span>${d.done} of ${d.total} done</span></div>
  <p class="su-d">Three steps and clips start flowing. Everything is saved on this computer.</p><ol>`+d.steps.map((s,i)=>`<li class="${s.done?"done":""}"><span class="su-n" aria-hidden="true">${s.done?"✓":i+1}</span>
  <div><div class="su-t">${SU_TXT(s.title)}${s.done?'<span class="sr"> (done)</span>':""}</div><div class="su-s">${SU_TXT(s.detail)}</div>${s.done?"":`<a class="su-go" href="${SU_TXT(s.href)}">Open</a>`}</div></li>`).join("")+`</ol></section>`;
  box.hidden=false}catch(e){}}
loadSetup();setInterval(loadSetup,30000);addEventListener("hashchange",()=>{if(!location.hash.startsWith("#settings"))loadSetup()});
load(true);setInterval(()=>load(false).catch(()=>{}),30000);
</script></body></html>
"""


from . import panel as _panel  # noqa: E402

PAGE = (PAGE.replace("</style>", _panel.CSS + _panel.FEED_CSS + "</style>", 1)
        .replace('<main id="list"></main>', _panel.FEED_HTML + '<main id="list"></main>', 1)
        .replace("</script></body></html>", "</script><script>" + _panel.FEED_JS + "</script></body></html>", 1)
        .replace('<button class="hbtn" id="ex">Export ready clips</button>',
                 '<button class="hbtn" id="ex">Export ready clips</button>' + _panel.BUTTON, 1)
        .replace('<main id="list"></main>', '<main id="list"></main>' + _panel.HTML, 1)
        .replace("</script></body></html>", "</script><script>" + _panel.JS + "</script></body></html>", 1))
