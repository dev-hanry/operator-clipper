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


def test_api_key_pool_add_list_move_and_remove_masks_all_key_values(api):
    from clipper import api_pool

    key_a = "gsk_" + "A" * 24
    key_b = "gsk_" + "B" * 24

    st, body = api.post("/api/keys/pool/groq/add", {"value": key_a})
    assert st == 200 and key_a not in body
    assert json.loads(body)["added"] is True

    st, body = api.post("/api/keys/pool/groq/add", {"value": key_b})
    assert st == 200 and key_b not in body

    st, body = api.get("/api/ai/key-pool/groq")
    data = json.loads(body)
    assert st == 200 and key_a not in body and key_b not in body
    assert data["pool_count"] == 2
    assert data["effective_count"] == 2
    assert data["keys"][0]["label"].endswith("AAAA")
    assert data["keys"][1]["label"].endswith("BBBB")

    st, body = api.post("/api/keys/pool/groq/move", {"index": 1, "direction": "up"})
    assert st == 200
    assert api_pool.stored_keys("groq") == [key_b, key_a]

    st, body = api.post("/api/keys/pool/groq/remove", {"index": 0})
    assert st == 200 and key_a not in body and key_b not in body
    assert api_pool.stored_keys("groq") == [key_a]

    st, body = api.get("/api/ai/key-pool/groq")
    assert st == 200 and key_a not in body
    assert json.loads(body)["pool_count"] == 1


def test_api_key_pool_rejects_invalid_provider_key_and_index(api):
    st, _ = api.get("/api/ai/key-pool/not-a-provider")
    assert st == 404

    bad = "not-a-groq-key"
    st, body = api.post("/api/keys/pool/groq/add", {"value": bad})
    assert st == 400 and bad not in body

    st, body = api.post("/api/keys/pool/groq/remove", {"index": 0})
    assert st == 400

    st, body = api.post("/api/keys/pool/groq/move", {"index": 0, "direction": "sideways"})
    assert st == 400


def test_pool_only_provider_is_selected_in_auto_mode_and_reported_ready(cfg):
    from clipper import api_pool

    key = "gsk_" + "C" * 24
    api_pool.add_key("groq", key)
    cfg.ai.backend = "auto"

    assert ai.provider_key("groq") is None  # the legacy single-key slot is empty
    assert ai._provider_has_keys("groq", ai.provider_key("groq"), "GROQ_API_KEY")
    assert ai.active_backend(cfg) == "groq"
    status = ai.status(cfg)
    assert status["backend"] == "groq" and status["ready"] is True
    assert status["providers"]["groq"]["configured"] is True
    assert status["providers"]["groq"]["pool_key_count"] == 1


def test_ai_settings_are_split_into_active_ai_and_api_keys_screens():
    from clipper import panel

    # Active AI: choose the service, pick the model, save, test. No key entry in here any more.
    for needle in ('id="s-ai"', 'id="ai-backend"', 'id="ai-state"', 'id="ai-test"', 'data-save="aiconn"'):
        assert needle in panel.HTML
    # API Keys: add, list, switch, remove, and the one place for the backup (failover) setting.
    for needle in ('id="s-keys"', 'id="km-add"', 'id="km-form"', 'id="km-list"', 'id="km-failover"', 'id="km-pick"'):
        assert needle in panel.HTML
    for needle in ('data-km="switch"', 'data-km="remove"', "/api/ai/switch", "/api/ai/keys"):
        assert needle in panel.JS
    # The three mixed-up key forms and the second provider picker are gone from the active section.
    for gone in ('id="ai-pool-provider"', 'id="ai-pool-key"', 'id="ai-key"', 'id="ai-oai-key"', 'id="ai-provider-fallback"'):
        assert gone not in panel.HTML


def test_ai_test_route_ok_and_scrubbed_error(api, cfg, monkeypatch):
    secrets.set(ai.KEY_SECRET, KEY)
    monkeypatch.setattr(ai, "check_connection", lambda c: {"ok": True, "backend": "api", "model": "claude-opus-5-5", "reply": "pong"})
    st, body = api.post("/api/ai/test")
    d = json.loads(body)
    assert st == 200 and d["ok"] is True and d["backend"] == "api" and d["model"] == "claude-opus-5-5"
    assert d["label"] == "Anthropic (Claude)" and d["message"] == "Anthropic (Claude) is working."

    def boom(c):
        raise RuntimeError(f"upstream said no for {KEY}")
    monkeypatch.setattr(ai, "check_connection", boom)
    st, body = api.post("/api/ai/test")
    d = json.loads(body)
    assert st == 502 and d["ok"] is False and KEY not in body and d["backend"] == "api"


def test_settings_route_saves_backend_and_model(api):
    st, body = api.post("/api/settings", {"ai": {
        "backend": "api", "api_model": "claude-sonnet-5-5", "allow_provider_fallback": True
    }})
    assert st == 200, body
    d = json.loads(api.get("/api/settings")[1])
    assert d["settings"]["ai"]["backend"] == "api" and d["settings"]["ai"]["api_model"] == "claude-sonnet-5-5"
    assert d["settings"]["ai"]["allow_provider_fallback"] is True
    assert api.post("/api/settings", {"ai": {"backend": "gpt"}})[0] == 400


def test_openai_model_discovery_uses_key_from_api_key_pool(api, cfg, monkeypatch):
    from clipper import api_pool

    openai_key = "sk-proj-" + "A" * 40
    api_pool.add_key("custom", openai_key)
    cfg.ai.custom_url = "https://api.openai.com/v1"
    captured = {}

    def fake_http_json(url, *, method="GET", body=None, key=None, timeout=30.0):
        captured.update(url=url, method=method, key=key)
        return {"data": [{"id": "gpt-4o-mini"}, {"id": "gpt-4.1"}]}

    monkeypatch.setattr(ai, "_http_json", fake_http_json)
    status, body = api.post("/api/ai/models", {"provider": "custom"})

    result = json.loads(body)
    assert status == 200 and result["ok"] is True
    assert [model["id"] for model in result["models"]] == ["gpt-4.1", "gpt-4o-mini"]
    assert captured == {
        "url": "https://api.openai.com/v1/models",
        "method": "GET",
        "key": openai_key,
    }
    assert openai_key not in body

