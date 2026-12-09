"""The Anthropic key routes mirror the write-only YouTube key pattern: the key goes in, is never returned."""
from __future__ import annotations

import json

from clipper import ai, secrets

KEY = "sk-ant-api03-" + "Zq8Xw7Vv6Uu5Tt4Ss3Rr2Pp1Oo" * 2


def test_set_status_remove_never_returns_the_key(api, cfg):
    st, body = api.get("/api/ai")
    assert st == 200 and json.loads(body)["configured"] is False

    st, body = api.post("/api/keys/anthropic", {"value": KEY})
    assert st == 200 and KEY not in body
    assert json.loads(body) == {"ok": True, "name": "anthropic", "set": True}
    assert secrets.get(ai.KEY_SECRET) == KEY                      # stored under the documented name

    st, body = api.get("/api/ai")
    d = json.loads(body)
    assert st == 200 and KEY not in body
    assert d["configured"] is True and d["backend"] == "api" and d["ready"] is True

    st, body = api.get("/api/accounts")
    assert KEY not in body and json.loads(body)["keys"]["anthropic"] is True

    st, body = api.post("/api/keys/anthropic/remove", {})
    assert st == 200 and KEY not in body and json.loads(body)["set"] is False
    assert secrets.get(ai.KEY_SECRET) is None
    assert json.loads(api.get("/api/ai")[1])["configured"] is False


def test_bad_key_is_rejected_without_echoing_it(api):
    bad = "not-a-key-" + "x" * 30
    st, body = api.post("/api/keys/anthropic", {"value": bad})
    assert st == 400 and bad not in body and "sk-ant-" in body
    st, _ = api.post("/api/keys/anthropic", {})
    assert st == 400
    st, _ = api.post("/api/keys/nope", {"value": KEY})
    assert st == 400


def test_post_requires_the_review_header(api):
    import urllib.error
    import urllib.request
    req = urllib.request.Request(api.base + "/api/keys/anthropic", data=b'{"value": "x"}', method="POST",
                                 headers={"Cookie": f"clipper_ui={api.srv.ui_key}", "Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req, timeout=10)
        assert False, "expected 403"
    except urllib.error.HTTPError as e:
        assert e.code == 403
        assert e.headers.get("Connection") == "close"
        assert b"missing X-Review header" in e.read()


def test_ai_test_route_ok_and_scrubbed_error(api, cfg, monkeypatch):
    secrets.set(ai.KEY_SECRET, KEY)
    monkeypatch.setattr(ai, "check_connection", lambda c: {"ok": True, "backend": "api", "model": "claude-opus-5-5", "reply": "pong"})
    st, body = api.post("/api/ai/test")
    assert st == 200 and json.loads(body) == {"ok": True, "backend": "api", "model": "claude-opus-5-5"}

    def boom(c):
        raise RuntimeError(f"upstream said no for {KEY}")
    monkeypatch.setattr(ai, "check_connection", boom)
    st, body = api.post("/api/ai/test")
    d = json.loads(body)
    assert st == 502 and d["ok"] is False and KEY not in body and d["backend"] == "api"


def test_settings_route_saves_backend_and_model(api):
    st, body = api.post("/api/settings", {"ai": {"backend": "api", "api_model": "claude-sonnet-5-5"}})
    assert st == 200, body
    d = json.loads(api.get("/api/settings")[1])
    assert d["settings"]["ai"]["backend"] == "api" and d["settings"]["ai"]["api_model"] == "claude-sonnet-5-5"
    assert api.post("/api/settings", {"ai": {"backend": "gpt"}})[0] == 400
