"""Review-server endpoints for accounts, sign-in, keys, posting and diagnostics. Each function takes the request
Handler (`h`) and returns nothing: it writes the response itself. No response here ever contains a secret."""
from __future__ import annotations

import logging
import platform
import re
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path

from . import accounts, connect, instagram, posting, secrets, youtube
from . import config as C
from .platform_utils import popen_kwargs

log = logging.getLogger("clipper.review")
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def _expiry_days(cfg, conn: dict):
    exp = conn.get("expires")
    return None if not exp else round((float(exp) - time.time()) / 86400.0, 1)


def connections_view(cfg) -> list[dict]:
    out = []
    users: dict[str, list[str]] = {}
    for a in accounts.list(cfg, "instagram"):
        users.setdefault(a.get("connection") or "", []).append(a["id"])
    for c in accounts.connections(cfg):
        has = secrets.has(c.get("secret") or "")
        exp = c.get("expires")
        state = "not_connected" if not has else ("expired" if exp and float(exp) <= time.time() else "connected")
        out.append({"id": c["id"], "platform": c.get("platform"), "label": c.get("label"), "token_kind": c.get("token_kind"),
                    "expires": exp, "days_left": _expiry_days(cfg, c), "added": c.get("added"), "state": state,
                    "accounts": users.get(c["id"], [])})
    return out


def get_accounts(h):
    from . import ai
    cfg, store = h.cfg, h.store
    now = time.time()
    w = h._watcher()["running"]
    data = accounts.load(cfg)
    mig = dict(data.get("migration") or {})
    h._json({"ok": True,
             "accounts": [posting.summary(cfg, store, a, now, watcher_running=w) for a in data["accounts"]],
             "connections": connections_view(cfg),
             "google": {"client_secret": secrets.has("google:client_secret")},
             "keys": {"youtube_api": secrets.has("key:youtube_api"),
                       "anthropic": ai._provider_has_keys("anthropic", ai.api_key(), "ANTHROPIC_API_KEY")},
             "secret_backend": secrets.backend(),
             "ceilings": accounts.CEILING,
             "watcher_running": w,
             "migration": {k: mig.get(k) for k in ("at", "from_files", "files_safe_to_delete_after_check", "posts_backfilled")
                           if k in mig}})


def post_account(h, account_id: str, payload: dict):
    cfg = h.cfg
    if not ID_RE.match(account_id) or not accounts.get(cfg, account_id):
        return h._err(404, "no such account")
    try:
        new, warns = accounts.update(cfg, account_id, payload)
    except accounts.AccountError as e:
        return h._err(400, str(e))
    h._json({"ok": True, "account": posting.summary(cfg, h.store, new, watcher_running=h._watcher()["running"]),
             "warnings": warns})


def remove_account(h, account_id: str):
    if not ID_RE.match(account_id) or not accounts.remove(h.cfg, account_id):
        return h._err(404, "no such account")
    h._json({"ok": True, "removed": account_id})


def test_account(h, account_id: str):
    a = accounts.get(h.cfg, account_id) if ID_RE.match(account_id) else None
    if not a:
        return h._err(404, "no such account")
    h._json(connect.test_account(h.cfg, a))


def post_client_secret(h, payload: dict):
    try:
        res = connect.store_client_secret(h.cfg, payload.get("json"))
    except connect.ConnectError as e:
        return h._err(400, str(e))
    h._json(res)


def post_key(h, name: str, payload: dict, remove: bool):
    try:
        if remove:
            connect.remove_key(h.cfg, name)
        else:
            connect.set_key(h.cfg, name, payload.get("value"))
    except connect.ConnectError as e:
        return h._err(400, str(e))
    h._json({"ok": True, "name": name, "set": not remove})


def get_ai(h):
    """Settings > AI status: whether a key is stored and which backend is active. Never contains any key."""
    from . import ai
    st = ai.status(h.cfg)
    h._json({"ok": True, **st})


def _api_pool_provider(provider: str):
    """Return safe metadata for a supported API key pool."""
    from . import ai
    provider = str(provider or "").strip().lower()
    if provider == "anthropic":
        return {
            "id": "anthropic", "label": "Anthropic",
            "secret": ai.KEY_SECRET, "env": "ANTHROPIC_API_KEY",
            "legacy_key": ai.api_key(), "shape_name": "anthropic",
        }
    spec = ai.OPENAI_PROVIDERS.get(provider)
    if not spec:
        return None
    return {
        "id": provider, "label": spec["label"], "secret": spec["secret"],
        "env": spec.get("env", ""), "legacy_key": ai.provider_key(provider),
        "shape_name": "custom_ai" if provider == "custom" else provider,
    }


def get_key_pool(h, provider: str):
    """GET /api/ai/key-pool/<provider>. Only masked labels leave the server."""
    from . import api_pool
    info = _api_pool_provider(provider)
    if info is None:
        return h._err(404, "unknown API key pool")
    secrets.prime([f"api_pool:{info['id']}", info["secret"]])
    try:
        saved = api_pool.stored_keys(info["id"])
        effective = api_pool.keys_for(info["id"], info["legacy_key"], info["env"])
    except Exception as e:  # noqa: BLE001
        return h._json({"ok": False, "error": secrets.scrub(str(e) or e.__class__.__name__)[:250]}, 500)
    entries = [
        {"index": i, "label": f"Key {i + 1}  ·  ending {key[-4:]}" if len(key) >= 4 else f"Key {i + 1}"}
        for i, key in enumerate(saved)
    ]
    saved_set = set(saved)
    external_count = sum(1 for key in effective if key not in saved_set)
    h._json({
        "ok": True, "provider": info["id"], "label": info["label"],
        "keys": entries, "pool_count": len(saved),
        "external_count": external_count, "effective_count": len(effective),
    })


def post_key_pool(h, provider: str, action: str, payload: dict):
    """Add, remove, or reorder one provider's editable API key pool."""
    from . import api_pool, connect
    info = _api_pool_provider(provider)
    if info is None:
        return h._err(404, "unknown API key pool")
    secrets.prime([f"api_pool:{info['id']}", info["secret"]])
    try:
        if action == "add":
            value = payload.get("value")
            shape = connect.KEY_SHAPES[info["shape_name"]]
            if not isinstance(value, str) or not shape.fullmatch(value.strip()):
                return h._err(400, connect.KEY_HINTS[info["shape_name"]])
            value = value.strip()
            before = api_pool.stored_keys(info["id"])
            count = api_pool.add_key(info["id"], value)
            added = value not in before
            h._json({
                "ok": True, "added": added, "pool_count": count,
                "message": "Key added to the pool." if added else "That key is already in this pool.",
            })
            return
        if action == "remove":
            index = payload.get("index")
            if isinstance(index, bool) or not isinstance(index, int):
                return h._err(400, "key index must be a whole number")
            fp = payload.get("fp")
            if fp is not None and not isinstance(fp, str):
                return h._err(400, "key fingerprint must be text")
            count = api_pool.remove_key(info["id"], index, expect_fp=fp)
            h._json({"ok": True, "pool_count": count, "message": "Key removed."})
            return
        if action == "move":
            index = payload.get("index")
            direction = payload.get("direction")
            if isinstance(index, bool) or not isinstance(index, int):
                return h._err(400, "key index must be a whole number")
            if direction not in ("up", "down"):
                return h._err(400, "direction must be 'up' or 'down'")
            api_pool.move_key(info["id"], index, direction)
            h._json({"ok": True, "message": "Key priority updated."})
            return
        return h._err(404, "unknown key pool action")
    except IndexError as e:
        return h._err(400, str(e))
    except ValueError as e:
        return h._err(400, str(e))
    except Exception as e:  # noqa: BLE001
        log.exception("API key pool update failed for %s", info["id"])
        return h._json({"ok": False, "error": secrets.scrub(str(e) or e.__class__.__name__)[:250]}, 500)


def post_ai_models(h, payload: dict):
    """POST /api/ai/models: auto-discover available models from an OpenAI-compatible provider."""
    from . import ai
    provider = str(payload.get("provider") or "").strip().lower()
    base_url = str(payload.get("base_url") or "").strip() or None
    if provider not in ai.OPENAI_PROVIDERS:
        return h._err(400, f"unknown provider: {provider}")
    spec = ai.OPENAI_PROVIDERS[provider]
    secrets.prime([spec["secret"]])
    try:
        models = ai.discover_models(h.cfg, provider, base_url=base_url)
    except Exception as e:  # noqa: BLE001
        msg = secrets.scrub(str(e) or e.__class__.__name__)[:400]
        return h._json({"ok": False, "error": msg, "provider": provider, "models": []}, 502)
    h._json({"ok": True, "provider": provider, "models": models})


def plain_ai_error(label: str, message: str) -> str:
    """Turn a provider failure into one plain sentence that says what to do next."""
    m = (message or "").lower()
    if any(t in m for t in ("rejected the api key", "http 401", "http 403", "authentication", "invalid api key",
                            "incorrect api key", "permission denied", "unauthorized")):
        return f"{label} did not accept the key. Remove it and add a new one."
    if any(t in m for t in ("rate limit", "http 429", "quota", "spending limit", "limit reached")):
        return f"{label} says the limit was reached. Wait a little, or add another key for it."
    if "no model selected" in m or "pick a model" in m:
        return f"{label} needs a model. Choose one in Active AI."
    if "base url" in m or "web address" in m:
        return f"{label} needs a web address. Add it in Active AI."
    if "no " in m and ("api key" in m or " key" in m) and "add one" in m:
        return f"{label} has no key yet. Add one in API Keys."
    if any(t in m for t in ("could not reach", "timed out", "timeout", "connection", "name or service", "refused",
                            "unreachable")):
        return f"Could not reach {label}. Check your internet connection, or that it is running."
    if "http 5" in m or "temporarily unavailable" in m:
        return f"{label} is having problems right now. Try again in a minute."
    if "not connected" in m or "not found" in m:
        return f"{label} is not set up yet."
    return f"{label} did not answer. Try again, or check the key."


def post_ai_test(h):
    """POST /api/ai/test: one tiny real call with the ACTIVE service only (the "Test AI" button).

    The result names the service, model and key ending that actually answered; it never falls over to another
    service. Errors are scrubbed and translated into plain words.
    """
    from . import ai
    cfg = h.cfg
    secrets.prime([ai.KEY_SECRET, *(s["secret"] for s in ai.OPENAI_PROVIDERS.values())])
    act = ai.active_backend(cfg)
    label = "The AI" if act == "none" else _display_name(cfg, "anthropic" if act == "api" else act)
    try:
        res = ai.check_connection(cfg)
    except Exception as e:  # noqa: BLE001
        detail = secrets.scrub(str(e) or e.__class__.__name__)[:400]
        return h._json({"ok": False, "error": plain_ai_error(label, detail), "detail": detail,
                        "backend": act, "label": label}, 502)
    h._json({"ok": True, "backend": res["backend"], "label": label, "model": res["model"],
             "key_tail": res.get("key_tail", ""), "message": f"{label} is working."})


# ------------------------------------------------------------------ API Keys screen
KEY_SERVICES = ("anthropic", "groq", "gemini", "opencode", "ollama", "custom")
SERVICE_NAMES = {"anthropic": "Anthropic (Claude)", "groq": "Groq", "gemini": "Google Gemini",
                 "opencode": "OpenCode Go", "ollama": "Ollama (on this computer)", "custom": "Custom service"}
OPENAI_URL = "https://api.openai.com/v1"
# One line per service: where the key comes from and what it looks like. No jargon.
KEY_HELP = {
    "anthropic": {"where": "Copy it from console.anthropic.com, under API keys.", "ph": "sk-ant-..."},
    "groq": {"where": "Copy it from console.groq.com, under API Keys. It has a free plan.", "ph": "gsk_..."},
    "gemini": {"where": "Copy it from aistudio.google.com, under Get API key. It has a free plan.", "ph": "AIza..."},
    "opencode": {"where": "Copy it from opencode.ai if you have one. It is optional for the free models.", "ph": "Key (optional)"},
    "ollama": {"where": "Usually no key is needed. Ollama runs on your own computer.", "ph": "Key (usually blank)"},
    "custom": {"where": "Paste the key and the web address from the service you use.", "ph": "Key"},
}


def _display_name(cfg, service: str) -> str:
    """Name people see for a service; a Custom service pointing at OpenAI is shown as OpenAI."""
    from . import ai
    if service == "cli":
        return "Claude Code"
    if service == "auto":
        return "Choose automatically"
    service = "anthropic" if service == "api" else service
    if service == "custom" and "api.openai.com" in ai.provider_base_url("custom", cfg):
        return "OpenAI"
    return SERVICE_NAMES.get(service) or ai.service_label(service)


def _key_entries(info: dict) -> list[dict]:
    """Every key a service can use, from all three places, as masked rows. Never contains key material."""
    from . import ai, api_pool
    saved = api_pool.stored_keys(info["id"])
    effective = api_pool.keys_for(info["id"], info["legacy_key"], info["env"])
    single = ai.stored_api_key(info["secret"])
    rows: list[dict] = []
    for i, key in enumerate(saved):
        fp = api_pool.fingerprint(key)
        rows.append({"id": f"pool:{fp}", "source": "pool", "index": i, "fp": fp, "tail": api_pool.tail(key),
                     "removable": True})
    for key in effective:
        if key in saved:
            continue
        fp = api_pool.fingerprint(key)
        if single and key == single:
            rows.append({"id": f"single:{fp}", "source": "single", "route": info["shape_name"],
                         "tail": api_pool.tail(key), "removable": True})
        else:
            rows.append({"id": f"env:{fp}", "source": "env", "tail": api_pool.tail(key), "removable": False})
    return rows


def get_ai_keys(h):
    """GET /api/ai/keys: the API Keys screen in one response. Masked keys only."""
    from . import ai
    cfg = h.cfg
    secrets.prime([ai.KEY_SECRET, *(s["secret"] for s in ai.OPENAI_PROVIDERS.values()),
                   *(f"api_pool:{p}" for p in KEY_SERVICES)])
    active = ai.active_backend(cfg)
    setting = ai.backend_setting(cfg)
    services = []
    try:
        for pid in KEY_SERVICES:
            info = _api_pool_provider(pid)
            rows = _key_entries(info)
            backend = "api" if pid == "anthropic" else pid
            is_active = active == backend
            if not rows and not is_active:
                continue
            can_switch, reason, needs_model = True, "", False
            try:
                ai.plan_switch(cfg, pid)
            except ai.NeedsModel:
                needs_model = True
            except ai.SwitchError as e:
                can_switch, reason = False, str(e)
            spec = ai.OPENAI_PROVIDERS.get(pid) or {}
            services.append({
                "id": pid, "backend": backend, "name": _display_name(cfg, pid), "active": is_active,
                "keys": rows, "key_required": bool(spec.get("key_required", True)),
                "model": ai.provider_model(cfg, pid), "needs_model": needs_model,
                "can_switch": can_switch, "reason": reason,
                "url": ai.provider_base_url(pid, cfg) if pid in ("ollama", "custom") else "",
            })
    except Exception as e:  # noqa: BLE001
        return h._json({"ok": False, "error": secrets.scrub(str(e) or e.__class__.__name__)[:250]}, 500)
    catalog = [{"id": pid, "provider": pid, "name": SERVICE_NAMES[pid], **KEY_HELP[pid],
                "needs_url": pid in ("ollama", "custom"),
                "default_url": ai.OPENAI_PROVIDERS[pid]["base_url"] if pid == "ollama" else "",
                "key_required": bool((ai.OPENAI_PROVIDERS.get(pid) or {}).get("key_required", True))}
               for pid in KEY_SERVICES]
    catalog.insert(len(catalog) - 1, {"id": "openai", "provider": "custom", "name": "OpenAI (ChatGPT)",
                                      "where": "Copy it from platform.openai.com, under API keys.", "ph": "sk-...",
                                      "needs_url": False, "default_url": OPENAI_URL, "fixed_url": OPENAI_URL,
                                      "key_required": True})
    h._json({"ok": True, "services": services, "catalog": catalog, "active": active,
             "active_name": _display_name(cfg, active) if active != "none" else "",
             "via_auto": setting == "auto", "failover": bool(getattr(cfg.ai, "allow_provider_fallback", False))})


def post_ai_switch(h, payload: dict):
    """POST /api/ai/switch: make one service the active one. Same settings as the Active AI form, written together
    with the matching model, so there is no second source of truth."""
    from . import ai
    cfg = h.cfg
    provider = str(payload.get("provider") or "").strip().lower()
    secrets.prime([ai.KEY_SECRET, *(s["secret"] for s in ai.OPENAI_PROVIDERS.values()),
                   *(f"api_pool:{p}" for p in KEY_SERVICES)])
    model, vision = payload.get("model"), payload.get("vision_model")
    if model is not None and not isinstance(model, str) or vision is not None and not isinstance(vision, str):
        return h._err(400, "model must be text")
    try:
        patch = ai.plan_switch(cfg, provider, model if model and model.strip() else None, vision)
    except ai.NeedsModel as e:
        return h._json({"ok": True, "switched": False, "needs_model": True, "provider": provider, "message": str(e)})
    except ai.SwitchError as e:
        return h._err(400, str(e))
    try:
        C.update_settings(patch, cfg.path)
    except ValueError as e:
        return h._err(400, str(e))
    h.server.stamp = None   # make this server re-read the settings on the next request
    name = _display_name(cfg, provider)
    h._json({"ok": True, "switched": True, "backend": patch["ai"]["backend"],
             "message": f"Now using {name}. Press Test to check that it works."})


def get_setup(h):
    """GET /api/setup: the three first-run steps (AI, account, stream), from doctor's local checks. No paid calls."""
    from . import doctor
    h._json(doctor.setup_status(h.cfg))


def meta_connect(h, payload: dict):
    try:
        res = connect.meta_connect(h.cfg, payload.get("token"), payload.get("connection") or None)
    except connect.ConnectError as e:
        return h._err(400, str(e))
    h._json({"ok": True, **res})


def meta_accounts(h, conn_id: str):
    try:
        res = connect.meta_accounts(h.cfg, conn_id)
    except connect.ConnectError as e:
        return h._err(400, str(e))
    h._json({"ok": True, **res})


def instagram_add(h, payload: dict):
    cid, uid = payload.get("connection"), payload.get("ig_user_id")
    if not isinstance(cid, str) or not ID_RE.match(cid) or not isinstance(uid, (str, int)):
        return h._err(400, "connection and ig_user_id are required")
    try:
        acct = connect.instagram_add(h.cfg, cid, uid)
    except connect.ConnectError as e:
        return h._err(400, str(e))
    from .accounts import backfill_legacy_posts
    backfill_legacy_posts(h.cfg, h.store)
    h._json({"ok": True, "account": posting.summary(h.cfg, h.store, acct, watcher_running=h._watcher()["running"])})


def meta_remove(h, conn_id: str, payload: dict):
    if not ID_RE.match(conn_id):
        return h._err(404, "no such connection")
    try:
        removed = accounts.remove_connection(h.cfg, conn_id, force=bool(payload.get("force")))
    except accounts.AccountError as e:
        return h._err(409 if "still use" in str(e) else 404, str(e))
    h._json({"ok": True, "removed_accounts": removed})


# ---------------------------------------------------------------- Google sign-in redirects
def google_start(h, query: str):
    from urllib.parse import parse_qs
    acct = (parse_qs(query).get("account") or ["new"])[0]
    if acct != "new" and not ID_RE.match(acct):
        return h._err(400, "bad account")
    host = (h.headers.get("Host") or "").strip()
    redirect = f"http://{host}/oauth/google/callback"
    try:
        url = connect.google_start(h.cfg, acct, redirect)
    except connect.ConnectError as e:
        return h.redirect("/#accounts?error=" + urllib.parse.quote(str(e)[:140]))
    except Exception as e:  # noqa: BLE001
        log.warning("google start failed: %s", e.__class__.__name__)
        return h.redirect("/#accounts?error=" + urllib.parse.quote("Could not start the Google sign-in"))
    h.redirect(url)


def google_callback(h, query: str):
    from urllib.parse import parse_qs
    q = parse_qs(query)
    try:
        dest = connect.google_callback(h.cfg, (q.get("state") or [""])[0], (q.get("code") or [None])[0],
                                       (q.get("error") or [None])[0])
    except connect.ConnectError as e:
        body = ("<!doctype html><meta charset=utf-8><title>Sign-in link expired</title>"
                "<body style='font:16px system-ui;padding:40px;max-width:560px'><h2>Sign-in link expired</h2>"
                f"<p>{_esc(str(e))}</p><p><a href='/#accounts'>Back to the Accounts page</a></p>")
        return h._send(400, body.encode(), "text/html; charset=utf-8")
    h.redirect(dest)


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


# ---------------------------------------------------------------- posting
def _posts_view(cfg, rows: list[dict]) -> list[dict]:
    names = {a["id"]: a.get("name") for a in accounts.list(cfg)}
    return [{"account_id": p["account_id"], "account_name": names.get(p["account_id"], p["account_id"]),
             "platform": p["platform"], "status": p["status"], "url": p.get("url") or "",
             "error": secrets.scrub(p.get("error") or "")} for p in rows]


def post_to(h, clip, payload: dict, save_text, clean_text):
    cfg, store = h.cfg, h.store
    ids = payload.get("accounts")
    if not isinstance(ids, list) or not ids or len(ids) > 30 or not all(isinstance(x, str) and ID_RE.match(x) for x in ids):
        return h._err(400, "accounts must be a non-empty list of account ids")
    if "title" in payload or "description" in payload:
        try:
            title, desc = clean_text(payload, clip)
        except ValueError as e:
            return h._err(400, str(e))
        save_text(store, clip["id"], title, desc)
    queue = bool(payload.get("queue"))
    if queue and not h._watcher()["running"]:
        return h._err(409, "the clipper is not running, so queued posts would wait. Post now instead, or start it.")
    res = posting.post_now(cfg, store, clip["id"], ids, queue=queue)
    body = {"ok": bool(res["accepted"]), "id": clip["id"], "accepted": res["accepted"], "rejected": res["rejected"],
            "queued": queue and bool(res["accepted"]), "posts": _posts_view(cfg, store.posts_for_clip(clip["id"]))}
    if not res["accepted"]:
        body["error"] = "; ".join(f"{r['account_id']}: {r['reason']}" for r in res["rejected"])[:400] or "nothing to post"
        return h._json(body, 409)
    h._json(body)


def legacy_post(h, clip, payload: dict, save_text, clean_text, postable):
    """POST /api/clips/<id>/post: the old YouTube button. Blocks until the upload ends, like it used to."""
    cfg, store = h.cfg, h.store
    cid = clip["id"]
    ch = payload.get("channel")
    if ch is not None and ch != "" and not isinstance(ch, str):
        return h._err(400, "bad channel")
    acct = posting.route_youtube(cfg, clip, ch or None)
    if acct is None:
        names = [a["id"] for a in accounts.list(cfg, "youtube")]
        if ch:
            return h._err(400, f"unknown channel {ch!r}; choose one of {names}")
        return h._err(409, "No YouTube account is set up yet. Connect one on the Accounts page.")
    fresh = store.get(cid)
    if fresh["status"] not in postable:
        return h._err(409, f"clip is {fresh['status']}, cannot post")
    try:
        title, desc = clean_text(payload, fresh)
    except ValueError as e:
        return h._err(400, str(e))
    if not Path(fresh.get("path") or "").is_file():
        return h._err(409, "video file is missing")
    save_text(store, cid, title, desc)
    res = posting.post_now(cfg, store, cid, [acct["id"]])
    if not res["accepted"]:
        why = res["rejected"][0]["reason"] if res["rejected"] else "could not start"
        if "not connected" in why or "expired" in why:
            flag = "" if acct["id"] == "yt-main" else f" ({acct['id']})"
            return h._err(409, f"Channel {acct.get('name')}{flag} is not signed in yet: connect it on the Accounts page "
                               "(or run .venv/bin/python -m clipper auth)")
        return h._err(409, why)
    res["wait"](None)
    p = store.get_post(cid, acct["id"]) or {}
    if p.get("status") == "posted":
        return h._json({"ok": True, "id": cid, "status": "uploaded", "url": p.get("url"), "video_id": p.get("remote_id"),
                        "account_id": acct["id"]})
    if p.get("status") == "queued":
        store.drop_queued(cid, acct["id"])
        return h._err(429, f"YouTube quota/upload limit reached ({secrets.scrub(p.get('error') or '')[:120]}). "
                           "Try again after midnight Pacific.")
    msg = secrets.scrub(p.get("error") or "upload did not complete")[:500]
    if re.search(r"not connected|reconnect|sign-in", msg, re.I):
        return h._err(409, f"Channel {acct.get('name')} is not signed in: {msg}")
    return h._err(502, f"upload failed: {msg}")


def legacy_post_ig(h, clip, payload: dict, save_text, clean_text):
    """POST /api/clips/<id>/post-ig: the old Instagram button (async; the page follows ig_status)."""
    cfg, store = h.cfg, h.store
    cid = clip["id"]
    ig = next((a for a in accounts.list(cfg, "instagram") if a.get("enabled", True)), None)
    if not ig or accounts.state(cfg, ig) in ("not_connected",):
        return h._err(409, "Instagram not connected (see INSTAGRAM_SETUP.md)")
    fresh = store.get(cid)
    if fresh.get("ig_status") in ("posted", "posting"):
        return h._err(409, f"already {fresh['ig_status']} on Instagram")
    if fresh["status"] in ("skipped", "uploading") or not Path(fresh.get("path") or "").is_file():
        return h._err(409, "clip has no video to post")
    if "title" in payload or "description" in payload:
        try:
            title, desc = clean_text(payload, fresh)
        except ValueError as e:
            return h._err(400, str(e))
        save_text(store, cid, title, desc)
    res = posting.post_now(cfg, store, cid, [ig["id"]])
    if not res["accepted"]:
        return h._err(409, res["rejected"][0]["reason"] if res["rejected"] else "could not start")
    h._json({"ok": True, "id": cid, "ig_status": "posting", "account_id": ig["id"]})


# ---------------------------------------------------------------- diagnostics
def _run(cmd: list[str], timeout: float = 6.0) -> str:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, **popen_kwargs(low=False))
        return ((r.stdout or r.stderr).strip().splitlines() or [""])[0][:160]
    except Exception as e:  # noqa: BLE001
        return f"unavailable ({e.__class__.__name__})"


def diagnostics_text(cfg, store, watcher: dict) -> str:
    import clipper
    secrets.prime(accounts.secret_names(cfg))
    newest = max((p.stat().st_mtime for p in Path(clipper.__file__).parent.glob("*.py")), default=0)
    lines = [f"Operator Clipper diagnostics ({time.strftime('%Y-%m-%d %H:%M:%S')})",
             f"app version: {clipper.__version__}; code built/changed: {time.strftime('%Y-%m-%d', time.localtime(newest))}",
             f"OS: {platform.platform()}", f"python: {sys.version.split()[0]} ({sys.executable})",
             f"ffmpeg: {_run([C.find_bin('ffmpeg') or 'ffmpeg', '-version'])}",
             f"streamlink: {_run([C.find_bin('streamlink') or 'streamlink', '--version'])}"]
    wb = C.find_bin(cfg.captions.whisper_bin)
    lines.append(f"whisper: {wb or 'not found'}" + (f" ({time.strftime('%Y-%m-%d', time.localtime(Path(wb).stat().st_mtime))})"
                                                    if wb and Path(wb).exists() else ""))
    lines += [f"secret backend: {secrets.backend()}", f"watcher running: {watcher['running']}", "", "accounts:"]
    now = time.time()
    for a in accounts.list(cfg):
        lim, st = a.get("limits") or {}, accounts.state(cfg, a, now)
        lines.append(f"  {a['id']} [{a['platform']}] state={st} mode={a.get('mode')} enabled={a.get('enabled', True)} "
                     f"today={store.posts_since(a['id'], now - 86400)}/{posting.cap_today(a, store, now)} limits={lim}")
    for c in accounts.connections(cfg):
        lines.append(f"  connection {c['id']} [{c.get('platform')}] kind={c.get('token_kind')} "
                     f"has_token={secrets.has(c.get('secret') or '')}")
    lines += ["", "last 200 log lines:"]
    try:
        tail = (Path(cfg.logs_dir) / "clipper.log").read_text(encoding="utf-8", errors="replace").splitlines()[-200:]
    except OSError:
        tail = ["(no log file)"]
    lines += tail
    return secrets.scrub(secrets.scrub("\n".join(lines))) + "\n"
