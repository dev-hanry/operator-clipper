"""Connecting accounts from the browser: Google sign-in (OAuth with PKCE on a loopback redirect), Meta token paste,
live account tests, and the YouTube API key. Secrets go straight into the secret store and never come back out.
"""
from __future__ import annotations

import json
import logging
import os
import re
import threading
import time
import urllib.parse

from . import accounts, instagram, secrets, youtube

log = logging.getLogger("clipper.connect")

SCOPES = [youtube.SCOPES[0], "https://www.googleapis.com/auth/youtube.readonly"]
PENDING_TTL_S = 600.0
PENDING_MAX = 5
CLIENT_SECRET_MAX = 16 * 1024
_pending: dict[str, dict] = {}
_plock = threading.Lock()


class ConnectError(ValueError):
    """A problem with a user-facing, already scrubbed message."""


class InsufficientScope(Exception):
    pass


# ---------------------------------------------------------------- Google client file
def store_client_secret(cfg, text) -> dict:
    """Validate the Desktop-app client JSON from Google Cloud and keep it in the secret store."""
    if not isinstance(text, str) or not text.strip():
        raise ConnectError("paste the contents of the client_secret JSON file")
    if len(text.encode("utf-8")) > CLIENT_SECRET_MAX:
        raise ConnectError("that file is too large to be a Google client file")
    try:
        d = json.loads(text)
    except ValueError:
        raise ConnectError("that is not valid JSON: paste the whole file you downloaded from Google Cloud") from None
    if not isinstance(d, dict):
        raise ConnectError("unexpected file layout")
    if "installed" not in d:
        if "web" in d:
            raise ConnectError("this is a 'Web application' client. Create a 'Desktop app' client in Google Cloud instead.")
        raise ConnectError("this does not look like a Google client file (no 'installed' section)")
    c = d["installed"]
    if not isinstance(c, dict) or not all(isinstance(c.get(k), str) and c.get(k) for k in
                                          ("client_id", "client_secret", "auth_uri", "token_uri")):
        raise ConnectError("the client file is missing client_id, client_secret, auth_uri or token_uri")
    if not c["auth_uri"].startswith("https://") or not c["token_uri"].startswith("https://"):
        raise ConnectError("auth_uri and token_uri must be https addresses")
    secrets.set("google:client_secret", json.dumps(d))
    return {"ok": True, "client_id_tail": "…" + c["client_id"][-12:]}


def client_config(cfg) -> dict | None:
    raw = secrets.get("google:client_secret")
    if not raw:
        return None
    try:
        return json.loads(raw)
    except ValueError:
        return None


# ---------------------------------------------------------------- Google sign-in
def _make_flow(config: dict, scopes, redirect_uri: str):
    from google_auth_oauthlib.flow import Flow
    return Flow.from_client_config(config, scopes=scopes, redirect_uri=redirect_uri, autogenerate_code_verifier=True)


def _channel_info(creds) -> dict:
    """{id, title, custom_url} of the signed-in Google account's channel. Raises InsufficientScope / ConnectError."""
    from googleapiclient.discovery import build
    from googleapiclient.errors import HttpError
    try:
        items = build("youtube", "v3", credentials=creds, cache_discovery=False).channels().list(
            part="snippet", mine=True).execute().get("items") or []
    except HttpError as e:
        if getattr(e.resp, "status", 0) in (401, 403):
            raise InsufficientScope() from None
        raise ConnectError("YouTube could not list your channel: " + secrets.scrub(e)[:150]) from None
    if not items:
        raise ConnectError("That Google account has no YouTube channel. Create the channel first, then connect again.")
    sn = items[0].get("snippet") or {}
    return {"id": items[0].get("id", ""), "title": sn.get("title") or "", "custom_url": sn.get("customUrl") or ""}


def google_start(cfg, account: str, redirect_uri: str) -> str:
    """Authorization URL for the Google consent screen. `account` is an existing YouTube account id or "new"."""
    conf = client_config(cfg)
    if not conf:
        raise ConnectError("Add the Google client file first (Accounts page, step 1).")
    if account != "new":
        a = accounts.get(cfg, account)
        if not a or a["platform"] != "youtube":
            raise ConnectError("no such YouTube account")
    flow = _make_flow(conf, SCOPES, redirect_uri)
    url, state = flow.authorization_url(access_type="offline", prompt="consent select_account",
                                        include_granted_scopes="true")
    now = time.time()
    with _plock:
        for k in [k for k, v in _pending.items() if now - v["at"] > PENDING_TTL_S]:
            _pending.pop(k, None)
        while len(_pending) >= PENDING_MAX:
            _pending.pop(min(_pending, key=lambda k: _pending[k]["at"]), None)
        _pending[state] = {"flow": flow, "account": account, "at": now}
    return url


def google_callback(cfg, state: str, code: str | None, error: str | None) -> str:
    """Finish the sign-in. Returns the page to send the browser to (/#accounts?connected=<id> or ?error=...)."""
    def fail(msg: str) -> str:
        return "/#accounts?error=" + urllib.parse.quote(secrets.scrub(msg)[:140])
    with _plock:
        pend = _pending.pop(state or "", None)
    if not pend or time.time() - pend["at"] > PENDING_TTL_S:
        raise ConnectError("This sign-in link is unknown or has expired. Start again from the Accounts page.")
    if error:
        return fail("Google sign-in was cancelled or refused (" + re.sub(r"[^A-Za-z0-9 _.-]", "", str(error))[:40] + ")")
    if not code:
        return fail("Google did not send a sign-in code")
    flow = pend["flow"]
    os.environ.setdefault("OAUTHLIB_RELAX_TOKEN_SCOPE", "1")     # Google may add scopes already granted before
    try:
        flow.fetch_token(code=code)
        creds = flow.credentials
    except Exception as e:  # noqa: BLE001
        return fail("Google sign-in failed: " + secrets.scrub(e)[:100])
    cred_json = creds.to_json()
    scopes = [str(s) for s in (creds.scopes or SCOPES)]
    want = pend["account"]
    try:
        ch = _channel_info(creds)
    except InsufficientScope:
        ch = None
    except ConnectError as e:
        return fail(str(e))
    existing = accounts.list(cfg, "youtube")
    target = None
    if ch:
        target = next((a for a in existing if a.get("remote_id") and a["remote_id"] == ch["id"]), None)
    if want != "new":
        named = next((a for a in existing if a["id"] == want), None)
        if named and target is None:
            if ch and named.get("remote_id") and named["remote_id"] != ch["id"]:
                return fail(f"That Google sign-in is for the channel {ch['title'] or ch['id']}, not {named.get('name')}. "
                            "Pick the right channel, or add it as a new account.")
            target = named
    if ch is None and target is None:
        return fail("Allow the 'view your YouTube account' permission so the channel can be identified.")
    acct = accounts.add_youtube(
        cfg, name=(ch or {}).get("title") or (target or {}).get("name") or "YouTube channel",
        remote_id=(ch or {}).get("id") or (target or {}).get("remote_id") or "",
        handle=(ch or {}).get("custom_url") or (target or {}).get("handle") or "",
        credentials_json=cred_json, scopes=scopes, account_id=(target or {}).get("id"))
    return "/#accounts?connected=" + urllib.parse.quote(acct["id"])


def pending_count() -> int:
    with _plock:
        return len(_pending)


# ---------------------------------------------------------------- Meta (Instagram)
def _clean_token(token) -> str:
    if not isinstance(token, str):
        raise ConnectError("token must be text")
    t = token.strip()
    if not (20 <= len(t) <= 1024) or any(c.isspace() for c in t):
        raise ConnectError("that does not look like an access token (20 to 1024 characters, no spaces)")
    return t


def _listing(cfg, res: dict) -> list[dict]:
    have = {a.get("remote_id") for a in accounts.list(cfg, "instagram")}
    return [{"id": a["id"], "username": a["username"], "picture": a["picture"], "added": a["id"] in have}
            for a in res["accounts"]]


def meta_connect(cfg, token, connection: str | None = None) -> dict:
    """Check a pasted token against Meta; keep it only when it works. -> {"connection", "accounts": [...]}"""
    tok = _clean_token(token)
    if connection and not accounts.connection(cfg, connection):
        raise ConnectError("no such connection")
    try:
        res = instagram.probe_token(cfg, tok)
    except instagram.IGError as e:
        raise ConnectError(instagram.mask(e, tok)[:300]) from None
    except Exception as e:  # noqa: BLE001
        raise ConnectError("Meta could not be reached: " + instagram.mask(e, tok)[:120]) from None
    conn = accounts.add_meta_connection(cfg, token=tok, token_kind=res["token_kind"], expires=res["expires"],
                                        conn_id=connection)
    if connection:
        for a in accounts.list(cfg, "instagram"):
            if a.get("connection") == connection:
                accounts.clear_runtime(cfg, a["id"])
    return {"connection": conn["id"], "accounts": _listing(cfg, res)}


def meta_accounts(cfg, conn_id: str) -> dict:
    conn = accounts.connection(cfg, conn_id)
    if not conn:
        raise ConnectError("no such connection")
    try:
        tok = instagram.connection_token(cfg, conn)
        res = instagram.probe_token(cfg, tok)
    except instagram.IGError as e:
        raise ConnectError(instagram.mask(e)[:300]) from None
    return {"connection": conn_id, "accounts": _listing(cfg, res)}


def instagram_add(cfg, conn_id: str, ig_user_id) -> dict:
    listing = meta_accounts(cfg, conn_id)["accounts"]
    ig_user_id = str(ig_user_id)
    hit = next((a for a in listing if a["id"] == ig_user_id), None)
    if not hit:
        raise ConnectError("that Instagram account is not reachable with this connection's token")
    try:
        return accounts.add_instagram(cfg, connection_id=conn_id, ig_user_id=ig_user_id, username=hit["username"])
    except accounts.AccountError as e:
        raise ConnectError(str(e)) from None


# ---------------------------------------------------------------- live account test
def test_account(cfg, acct: dict) -> dict:
    """The network check behind the Test button. Never returns a token."""
    if acct["platform"] == "youtube":
        try:
            creds = youtube.credentials_for(cfg, acct)
        except youtube.SetupNeeded as e:
            return {"ok": False, "state": "not_connected", "message": str(e)}
        try:
            ch = _channel_info(creds)
        except InsufficientScope:
            return {"ok": True, "state": "connected", "message": "connected (upload only). Reconnect to show the channel name."}
        except ConnectError as e:
            return {"ok": False, "state": "error", "message": str(e)}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "state": "error", "message": "YouTube check failed: " + secrets.scrub(e)[:150]}
        if not acct.get("remote_id") and ch["id"]:
            _set_remote(cfg, acct["id"], ch)
        return {"ok": True, "state": "connected", "message": f"connected: {ch['title']}",
                "channel": {"id": ch["id"], "title": ch["title"], "handle": ch["custom_url"]}}
    try:
        a, conn = instagram._need(cfg, acct)
        conn = instagram.ensure_fresh_connection(cfg, conn)
        tok = instagram.connection_token(cfg, conn)
        d = instagram._call("GET", f"{instagram.GRAPH}/{cfg.instagram.api_version}/{acct['remote_id']}?fields=id,username", tok)
        used, total = instagram.quota_for(cfg, acct)
        return {"ok": True, "state": "connected", "message": f"connected as @{d.get('username') or acct.get('name')}",
                "quota": {"used": used, "total": total}}
    except instagram.SetupNeeded as e:
        return {"ok": False, "state": "not_connected", "message": instagram.mask(e)[:300]}
    except instagram.IGError as e:
        return {"ok": False, "state": "error", "message": instagram.mask(e)[:300]}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "state": "error", "message": "Instagram check failed: " + secrets.scrub(e)[:150]}


def _set_remote(cfg, account_id: str, ch: dict):
    def work(data):
        for a in data["accounts"]:
            if a["id"] == account_id and not a.get("remote_id"):
                a["remote_id"] = ch["id"]
                if ch.get("custom_url") and not a.get("handle"):
                    a["handle"] = ch["custom_url"]
    accounts._mutate(cfg, work)


# ---------------------------------------------------------------- API keys
KEY_SHAPES = {"youtube_api": re.compile(r"AIza[0-9A-Za-z_\-]{35}"),
              "anthropic": re.compile(r"sk-ant-[A-Za-z0-9_\-]{20,400}"),
              "groq": re.compile(r"gsk_[A-Za-z0-9_\-]{10,400}"),
              "gemini": re.compile(r"(AIza[0-9A-Za-z_\-]{25,80}|AQ\.[A-Za-z0-9_\-.]{20,200})"),
              "opencode": re.compile(r"\S{4,500}"),
              "ollama": re.compile(r"\S{4,500}"),
              "custom_ai": re.compile(r"\S{4,500}")}
KEY_SECRETS = {"youtube_api": "key:youtube_api", "anthropic": "anthropic:api_key",
               "groq": "groq:api_key", "gemini": "gemini:api_key",
               "opencode": "opencode:api_key", "ollama": "ollama:api_key", "custom_ai": "custom_ai:api_key"}   # route name -> secret store name
KEY_HINTS = {"youtube_api": "that does not look like a YouTube Data API key (it starts with AIza and is 39 characters)",
             "anthropic": "that does not look like an Anthropic API key (it starts with sk-ant-)",
             "groq": "that does not look like a Groq API key (it starts with gsk_)",
             "gemini": "that does not look like a Gemini AI Studio API key (it starts with AIza or AQ.)",
             "opencode": "paste a valid OpenCode API key",
             "ollama": "paste a valid Ollama API key",
             "custom_ai": "paste a valid API key (no spaces)"}


def set_key(cfg, name: str, value) -> None:
    if name not in KEY_SHAPES:
        raise ConnectError("unknown key")
    if not isinstance(value, str) or not KEY_SHAPES[name].fullmatch(value.strip()):
        raise ConnectError(KEY_HINTS[name])
    secrets.set(KEY_SECRETS[name], value.strip())


def remove_key(cfg, name: str) -> None:
    if name not in KEY_SHAPES:
        raise ConnectError("unknown key")
    secrets.delete(KEY_SECRETS[name])
