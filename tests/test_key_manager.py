"""The API Keys screen and the Active AI screen share one configuration. These tests pin the behaviour a
non-technical person relies on: what is listed, what Switch does, and that Test AI only ever tests the active service."""
from __future__ import annotations

import json

import pytest

from clipper import ai, api_pool, secrets

GROQ_A = "gsk_" + "A1b2C3d4" * 3 + "7NEA"
GROQ_B = "gsk_" + "Z9y8X7w6" * 3 + "91PL"
GEM = "AIza" + "Qq1Ww2Ee" * 4 + "82KD"
ANTH = "sk-ant-" + "K" * 40 + "WXYZ"

ENV_NAMES = ("ANTHROPIC_API_KEY", "ANTHROPIC_API_KEYS", "GROQ_API_KEY", "GROQ_API_KEYS", "GEMINI_API_KEY",
             "GEMINI_API_KEYS", "OPENCODE_API_KEY", "OPENCODE_API_KEYS", "OLLAMA_API_KEY", "OLLAMA_API_KEYS",
             "OPENAI_API_KEY", "CUSTOM_API_KEYS")


@pytest.fixture(autouse=True)
def _no_env_keys(monkeypatch):
    for n in ENV_NAMES:
        monkeypatch.delenv(n, raising=False)


def _keys(api):
    st, body = api.get("/api/ai/keys")
    assert st == 200, body
    return json.loads(body), body


def _svc(d, sid):
    return next((s for s in d["services"] if s["id"] == sid), None)


def _set_backend(api, **ai_settings):
    assert api.post("/api/settings", {"ai": ai_settings})[0] == 200


def _fake_reply(monkeypatch, record, fail_for=()):
    """Replace the network: record (url, key, model) and answer 'pong' unless the key is in fail_for."""
    def fake(url, method="GET", body=None, key=None, timeout=30.0):
        record.append((url, key, (body or {}).get("model")))
        if key in fail_for:
            raise RuntimeError("HTTP 429: rate limit reached")
        return {"choices": [{"message": {"content": "pong"}}]}
    monkeypatch.setattr(ai, "_http_json", fake)


# ---------------------------------------------------------------- listing
def test_keys_from_different_providers_are_listed_masked(api):
    for prov, key in (("groq", GROQ_A), ("gemini", GEM), ("anthropic", ANTH)):
        assert api.post(f"/api/keys/pool/{prov}/add", {"value": key})[0] == 200
    d, body = _keys(api)
    assert {s["id"] for s in d["services"]} == {"groq", "gemini", "anthropic"}
    for key in (GROQ_A, GEM, ANTH):
        assert key not in body                              # no full key ever leaves the server
    assert _svc(d, "groq")["keys"][0]["tail"] == "7NEA"
    assert _svc(d, "gemini")["keys"][0]["tail"] == "82KD"
    assert _svc(d, "groq")["name"] == "Groq" and _svc(d, "gemini")["name"] == "Google Gemini"


def test_several_keys_for_one_provider_share_one_card(api):
    api.post("/api/keys/pool/groq/add", {"value": GROQ_A})
    api.post("/api/keys/pool/groq/add", {"value": GROQ_B})
    groq = _svc(_keys(api)[0], "groq")
    assert [k["tail"] for k in groq["keys"]] == ["7NEA", "91PL"]
    assert len({k["fp"] for k in groq["keys"]}) == 2 and all(k["source"] == "pool" for k in groq["keys"])


def test_single_key_and_environment_keys_are_listed_with_their_source(api, monkeypatch):
    api.post("/api/keys/groq", {"value": GROQ_A})                      # old single-key slot
    monkeypatch.setenv("GEMINI_API_KEY", GEM)
    d, body = _keys(api)
    g = _svc(d, "groq")["keys"][0]
    assert g["source"] == "single" and g["removable"] is True and g["route"] == "groq"
    e = _svc(d, "gemini")["keys"][0]
    assert e["source"] == "env" and e["removable"] is False
    assert GROQ_A not in body and GEM not in body
    assert api.post("/api/keys/groq/remove", {})[0] == 200               # the single key can be removed here
    assert _svc(_keys(api)[0], "groq") is None


# ---------------------------------------------------------------- remove
def test_removing_one_key_leaves_the_others_and_checks_the_fingerprint(api):
    api.post("/api/keys/pool/groq/add", {"value": GROQ_A})
    api.post("/api/keys/pool/groq/add", {"value": GROQ_B})
    api.post("/api/keys/pool/gemini/add", {"value": GEM})
    keys = _svc(_keys(api)[0], "groq")["keys"]
    st, body = api.post("/api/keys/pool/groq/remove", {"index": 0, "fp": "0000000000"})   # stale view of the list
    assert st == 400 and "changed" in body
    assert api_pool.stored_keys("groq") == [GROQ_A, GROQ_B]
    st, _ = api.post("/api/keys/pool/groq/remove", {"index": 0, "fp": keys[0]["fp"]})
    assert st == 200
    assert api_pool.stored_keys("groq") == [GROQ_B] and api_pool.stored_keys("gemini") == [GEM]


# ---------------------------------------------------------------- switch
def test_switch_changes_the_one_shared_active_setting(api):
    api.post("/api/keys/pool/groq/add", {"value": GROQ_A})
    api.post("/api/keys/pool/gemini/add", {"value": GEM})
    _set_backend(api, backend="gemini")
    d, _ = _keys(api)
    assert d["active"] == "gemini" and _svc(d, "gemini")["active"] and not _svc(d, "groq")["active"]
    st, body = api.post("/api/ai/switch", {"provider": "groq"})
    assert st == 200 and json.loads(body)["switched"] is True
    assert json.loads(api.get("/api/ai")[1])["backend"] == "groq"          # the Active AI screen sees it too
    assert json.loads(api.get("/api/settings")[1])["settings"]["ai"]["backend"] == "groq"
    d, _ = _keys(api)
    assert d["active"] == "groq" and _svc(d, "groq")["active"] and not _svc(d, "gemini")["active"]
    assert api_pool.stored_keys("gemini") == [GEM]                          # nothing else was touched


def test_switch_never_sends_one_companys_model_to_another(api):
    api.post("/api/keys/pool/groq/add", {"value": GROQ_A})
    api.post("/api/keys/pool/gemini/add", {"value": GEM})
    _set_backend(api, backend="gemini", openai_model="gemini-2.5-pro", openai_vision_model="gemini-2.5-pro")
    api.post("/api/ai/switch", {"provider": "groq"})
    s = json.loads(api.get("/api/settings")[1])["settings"]["ai"]
    assert s["openai_model"] == "" and s["openai_vision_model"] == ""        # Groq falls back to its own default
    assert json.loads(api.get("/api/ai")[1])["model"] == ai.OPENAI_PROVIDERS["groq"]["default_model"]
    api.post("/api/ai/switch", {"provider": "gemini"})                        # and coming back restores the choice
    s = json.loads(api.get("/api/settings")[1])["settings"]["ai"]
    assert s["openai_model"] == "gemini-2.5-pro" and s["openai_vision_model"] == "gemini-2.5-pro"


def test_switch_to_a_service_with_no_key_is_refused_in_plain_words(api):
    st, body = api.post("/api/ai/switch", {"provider": "groq"})
    assert st == 400 and "Add a Groq key first" in body
    assert json.loads(api.get("/api/settings")[1])["settings"]["ai"]["backend"] != "groq"
    assert api.post("/api/ai/switch", {"provider": "nope"})[0] == 400


def test_switch_asks_for_a_model_when_there_is_no_default_and_never_guesses(api):
    api.post("/api/keys/pool/custom/add", {"value": "sk-" + "c" * 30})
    api.post("/api/settings", {"ai": {"custom_url": "https://api.openai.com/v1"}})
    before = json.loads(api.get("/api/settings")[1])["settings"]["ai"]["backend"]
    st, body = api.post("/api/ai/switch", {"provider": "custom"})
    d = json.loads(body)
    assert st == 200 and d["switched"] is False and d["needs_model"] is True
    assert json.loads(api.get("/api/settings")[1])["settings"]["ai"]["backend"] == before   # nothing changed
    assert _svc(_keys(api)[0], "custom")["needs_model"] is True
    st, body = api.post("/api/ai/switch", {"provider": "custom", "model": "gpt-4o-mini"})
    assert st == 200 and json.loads(body)["switched"] is True
    ai_s = json.loads(api.get("/api/settings")[1])["settings"]["ai"]
    assert ai_s["backend"] == "custom" and ai_s["openai_model"] == "gpt-4o-mini"
    assert _svc(_keys(api)[0], "custom")["name"] == "OpenAI"                 # an OpenAI address is shown as OpenAI


# ---------------------------------------------------------------- Test AI tells the truth
def test_test_ai_tests_only_the_active_service_and_reports_what_answered(api, monkeypatch):
    api.post("/api/keys/pool/groq/add", {"value": GROQ_A})
    api.post("/api/keys/pool/gemini/add", {"value": GEM})
    calls: list = []
    _fake_reply(monkeypatch, calls)
    api.post("/api/ai/switch", {"provider": "gemini"})
    st, body = api.post("/api/ai/test")
    d = json.loads(body)
    assert st == 200 and d["backend"] == "gemini" and d["label"] == "Google Gemini"
    assert d["model"] == ai.OPENAI_PROVIDERS["gemini"]["default_model"] and d["key_tail"] == "82KD"
    assert [c[1] for c in calls] == [GEM] and "generativelanguage" in calls[0][0]    # only Gemini was called
    assert GEM not in body and GROQ_A not in body


def test_test_ai_never_fails_over_even_when_backup_is_on(api, monkeypatch):
    api.post("/api/keys/pool/groq/add", {"value": GROQ_A})
    api.post("/api/keys/pool/gemini/add", {"value": GEM})
    calls: list = []
    _fake_reply(monkeypatch, calls, fail_for=(GROQ_A,))
    api.post("/api/ai/switch", {"provider": "groq"})
    _set_backend(api, allow_provider_fallback=True)
    st, body = api.post("/api/ai/test")
    d = json.loads(body)
    assert st == 502 and d["ok"] is False and d["label"] == "Groq"
    assert "limit" in d["error"].lower()                                      # plain words, not "HTTP 429"
    assert all("generativelanguage" not in c[0] for c in calls)               # Gemini was never asked


def test_test_ai_reports_the_key_that_actually_answered_after_rotation(api, monkeypatch):
    api.post("/api/keys/pool/groq/add", {"value": GROQ_A})
    api.post("/api/keys/pool/groq/add", {"value": GROQ_B})
    api.post("/api/ai/switch", {"provider": "groq"})
    calls: list = []
    _fake_reply(monkeypatch, calls, fail_for=(GROQ_A, ))
    d = json.loads(api.post("/api/ai/test")[1])
    assert d["ok"] is True and d["key_tail"] == "91PL"                        # first key was rate limited, second answered
    assert [c[1] for c in calls].count(GROQ_B) == 1


# ---------------------------------------------------------------- failover keeps obeying its own setting
def test_run_claude_still_respects_the_failover_setting(api, cfg, monkeypatch):
    api.post("/api/keys/pool/groq/add", {"value": GROQ_A})
    api.post("/api/keys/pool/gemini/add", {"value": GEM})
    api.post("/api/ai/switch", {"provider": "groq"})
    calls: list = []
    _fake_reply(monkeypatch, calls, fail_for=(GROQ_A,))
    cfg.ai.backend, cfg.ai.allow_provider_fallback = "groq", False
    with pytest.raises(RuntimeError):
        ai.run_claude(cfg, "hi", raw=True)
    assert all("generativelanguage" not in c[0] for c in calls)
    cfg.ai.allow_provider_fallback = True
    assert ai.run_claude(cfg, "hi", raw=True) == "pong"
    assert any("generativelanguage" in c[0] for c in calls)


# ---------------------------------------------------------------- unit pieces
def test_plain_errors_say_what_to_do():
    from clipper.review_accounts import plain_ai_error as e
    assert "did not accept the key" in e("Groq", "Groq rejected the API key (HTTP 401)")
    assert "limit" in e("Groq", "HTTP 429: too many requests rate limit")
    assert "Could not reach" in e("Ollama", "connection refused")
    assert "needs a model" in e("Custom service", "No model selected for Custom: pick one")
    assert "has no key yet" in e("Groq", "No Groq API key: add one in Settings > API Keys.")


def test_remove_key_without_fingerprint_still_works_as_before():
    api_pool.add_key("groq", GROQ_A)
    assert api_pool.remove_key("groq", 0) == 0
    with pytest.raises(IndexError):
        api_pool.remove_key("groq", 0)


def test_tail_hides_short_values_and_fingerprint_is_stable():
    assert api_pool.tail("short") == "" and api_pool.tail(GROQ_A) == "7NEA"
    assert api_pool.fingerprint(GROQ_A) == api_pool.fingerprint(GROQ_A) != api_pool.fingerprint(GROQ_B)
    assert GROQ_A[:10] not in api_pool.fingerprint(GROQ_A)
