"""Integration tests for cross-provider AI failover."""
from types import SimpleNamespace
from unittest import mock

from clipper import ai


def test_auto_backend_prefers_configured_api_provider_over_cli():
    cfg = SimpleNamespace(ai=SimpleNamespace(backend="auto"))
    with mock.patch.object(ai, "api_key", return_value=None), \
         mock.patch.object(ai, "provider_key", side_effect=lambda p: "key" if p == "groq" else None), \
         mock.patch.object(ai, "provider_base_url", return_value="https://provider.example/v1"), \
         mock.patch.object(ai, "cli_found", return_value=True):
        assert ai.active_backend(cfg) == "groq"


def test_auto_backend_recognises_multi_key_environment(monkeypatch, cfg):
    for name in (
        "ANTHROPIC_API_KEY", "ANTHROPIC_API_KEYS",
        "GROQ_API_KEY", "GROQ_API_KEYS",
        "GEMINI_API_KEY", "GEMINI_API_KEYS",
        "OPENCODE_API_KEY", "OPENCODE_API_KEYS",
        "OLLAMA_API_KEY", "OLLAMA_API_KEYS",
        "OPENAI_API_KEY", "CUSTOM_API_KEYS",
    ):
        monkeypatch.delenv(name, raising=False)
    key_a = "gsk_" + "D" * 24
    key_b = "gsk_" + "E" * 24
    monkeypatch.setenv("GROQ_API_KEYS", key_a + "," + key_b)
    cfg.ai.backend = "auto"

    assert ai.active_backend(cfg) == "groq"
    status = ai.status(cfg)
    assert status["backend"] == "groq" and status["ready"] is True
    assert status["providers"]["groq"]["configured"] is True
    assert status["providers"]["groq"]["key_from_env"] is True
    assert status["providers"]["groq"]["effective_key_count"] == 2


def test_anthropic_pool_only_is_usable_in_auto_mode(cfg):
    from clipper import api_pool

    pool_key = "sk-ant-" + "P" * 32
    api_pool.add_key("anthropic", pool_key)
    cfg.ai.backend = "auto"

    assert ai.api_key() is None
    assert ai.active_backend(cfg) == "api"
    with mock.patch.object(ai, "_run_api", return_value={"score": 8}) as run_api:
        assert ai.run_claude(cfg, "test prompt") == {"score": 8}
    run_api.assert_called_once_with(cfg, "test prompt", None, False)


def test_pool_keys_do_not_hide_the_legacy_single_provider_key():
    from clipper import api_pool

    legacy = "gsk_" + "F" * 24
    pooled = "gsk_" + "G" * 24
    from clipper import secrets
    secrets.set(ai.OPENAI_PROVIDERS["groq"]["secret"], legacy)
    api_pool.add_key("groq", pooled)

    assert ai.provider_key("groq") == legacy
    assert api_pool.keys_for("groq", ai.provider_key("groq"), "GROQ_API_KEY") == [pooled, legacy]


def test_anthropic_quota_failure_falls_back_to_configured_groq():
    cfg = SimpleNamespace(ai=SimpleNamespace(openai_model="", openai_vision_model="", frames=True,
                                                 allow_provider_fallback=True))
    with mock.patch.object(ai, "active_backend", return_value="api"), \
         mock.patch.object(ai, "api_key", return_value="anthropic-key"), \
         mock.patch.object(ai, "_run_api", side_effect=RuntimeError("Anthropic rate limit or spending limit reached")), \
         mock.patch.object(ai, "provider_base_url", return_value="https://api.groq.com/openai/v1"), \
         mock.patch.object(ai, "provider_key", side_effect=lambda p: "groq-key" if p == "groq" else None), \
         mock.patch.object(ai, "openai_models", side_effect=lambda cfg, p, **kwargs: ("llama-3.3-70b-versatile", "") if p == "groq" else ("", "")), \
         mock.patch.object(ai, "_run_openai", return_value={"score": 8}) as run_openai, \
         mock.patch("clipper.api_pool.keys_for", return_value=["groq-key"]):
        result = ai.run_claude(cfg, "prompt")
    assert result == {"score": 8}
    run_openai.assert_called_once_with(cfg, "groq", "prompt", None, False, use_provider_default=True)


def _fake_groq_runtime(monkeypatch, keys, http_json):
    """Wire the real Groq request path to fake keys and a mocked HTTP response."""
    from clipper import api_pool, secrets

    monkeypatch.setitem(api_pool._NEXT, "groq", 0)
    monkeypatch.setattr(api_pool, "keys_for",
                        lambda provider, *args: list(keys) if provider == "groq" else [])
    monkeypatch.setattr(secrets, "prime", lambda *args, **kwargs: None)
    monkeypatch.setattr(secrets, "_remember", lambda *args, **kwargs: None)
    monkeypatch.setattr(ai, "provider_base_url",
                        lambda provider, cfg: "https://fake-groq.invalid/v1" if provider == "groq" else "")
    monkeypatch.setattr(ai, "provider_key",
                        lambda provider: "FAKE_GROQ_LEGACY_KEY" if provider == "groq" else None)
    monkeypatch.setattr(ai, "openai_models",
                        lambda cfg, provider, **kwargs: ("llama-3.3-70b-versatile", "") if provider == "groq" else ("", ""))
    monkeypatch.setattr(ai, "_http_json", http_json)


def test_openai_request_retries_without_temperature_when_model_rejects_it(monkeypatch):
    """An explicit temperature compatibility error retries once with the same key and payload."""
    attempted = []

    def fake_http(url, method, body, key, timeout):
        attempted.append((dict(body), key))
        if "temperature" in body:
            raise RuntimeError(
                'HTTP 400: {"error":{"message":"Unsupported value: temperature does not support 0.3 with this model"}}'
            )
        return {"choices": [{"message": {"content": '{"score": 8}'}}]}

    _fake_groq_runtime(monkeypatch, ["FAKE_GROQ_KEY"], fake_http)
    cfg = SimpleNamespace(ai=SimpleNamespace(frames=True, timeout_seconds=5))

    assert ai._run_openai(cfg, "groq", "test prompt") == {"score": 8}
    assert len(attempted) == 2
    first, second = attempted
    assert first[0]["temperature"] == 0.3
    assert "temperature" not in second[0]
    assert first[0]["model"] == second[0]["model"]
    assert first[0]["messages"] == second[0]["messages"]
    assert first[1] == second[1] == "FAKE_GROQ_KEY"


def test_openai_request_does_not_retry_unrelated_bad_request(monkeypatch):
    attempted = []

    def fake_http(url, method, body, key, timeout):
        attempted.append(dict(body))
        raise RuntimeError("HTTP 400: invalid message content")

    _fake_groq_runtime(monkeypatch, ["FAKE_GROQ_KEY"], fake_http)
    cfg = SimpleNamespace(ai=SimpleNamespace(frames=True, timeout_seconds=5))

    try:
        ai._run_openai(cfg, "groq", "test prompt")
        assert False, "expected the original HTTP 400 error"
    except RuntimeError as error:
        assert "invalid message content" in str(error)
    assert len(attempted) == 1
    assert attempted[0]["temperature"] == 0.3


def test_groq_request_rotates_to_second_fake_key_on_quota_error(monkeypatch):
    """Exercise the real _run_openai path without making a network request."""
    from clipper import api_pool

    key_a = "FAKE_GROQ_KEY_QUOTA_001"
    key_b = "FAKE_GROQ_KEY_HEALTHY_002"
    attempted = []

    def fake_http(url, method, body, key, timeout):
        attempted.append(key)
        if key == key_a:
            raise RuntimeError("HTTP 429: quota exceeded")
        return {"choices": [{"message": {"content": '{"score": 8}'}}]}

    _fake_groq_runtime(monkeypatch, [key_a, key_b], fake_http)
    cfg = SimpleNamespace(ai=SimpleNamespace(frames=True, timeout_seconds=5))

    assert ai._run_openai(cfg, "groq", "test prompt") == {"score": 8}
    assert attempted == [key_a, key_b]
    assert all(key.startswith("FAKE_") for key in attempted)


def test_anthropic_quota_falls_back_to_groq_and_rotates_fake_keys(monkeypatch):
    """Exercise run_claude -> Anthropic failure -> real Groq request path."""
    from clipper import api_pool

    key_a = "FAKE_GROQ_KEY_QUOTA_101"
    key_b = "FAKE_GROQ_KEY_HEALTHY_102"
    attempted = []

    def fake_http(url, method, body, key, timeout):
        attempted.append(key)
        if key == key_a:
            raise RuntimeError("HTTP 429: quota exceeded")
        return {"choices": [{"message": {"content": '{"score": 9}'}}]}

    _fake_groq_runtime(monkeypatch, [key_a, key_b], fake_http)
    monkeypatch.setattr(ai, "active_backend", lambda cfg: "api")
    monkeypatch.setattr(ai, "api_key", lambda: "FAKE_ANTHROPIC_KEY")
    monkeypatch.setattr(ai, "_run_api",
                        lambda *args, **kwargs: (_ for _ in ()).throw(
                            RuntimeError("Anthropic rate limit or spending limit reached")))

    cfg = SimpleNamespace(ai=SimpleNamespace(
        openai_model="", openai_vision_model="", frames=True, timeout_seconds=5,
        allow_provider_fallback=True,
    ))

    assert ai.run_claude(cfg, "test prompt") == {"score": 9}
    assert attempted == [key_a, key_b]


def test_key_pool_can_reuse_a_recovered_key_on_the_next_request():
    """A failed key is not blacklisted; round-robin selection can use it later."""
    from clipper import api_pool

    provider = "fake-recovery-test"
    key_a = "FAKE_PROVIDER_KEY_A"
    key_b = "FAKE_PROVIDER_KEY_B"
    api_pool._NEXT.pop(provider, None)
    attempted = []
    request_number = 1

    def fake_request(key):
        nonlocal request_number
        attempted.append((request_number, key))
        if request_number == 1 and key == key_a:
            raise RuntimeError("HTTP 429: quota exceeded")
        if request_number == 2 and key == key_b:
            raise RuntimeError("HTTP 429: quota exceeded")
        result = f"success-{request_number}"
        request_number += 1
        return result

    try:
        assert api_pool.call_with_rotation(provider, [key_a, key_b], fake_request) == "success-1"
        assert api_pool.call_with_rotation(provider, [key_a, key_b], fake_request) == "success-2"
        assert attempted == [
            (1, key_a), (1, key_b),
            (2, key_b), (2, key_a),
        ]
    finally:
        api_pool._NEXT.pop(provider, None)

def test_custom_primary_model_does_not_block_fallback_to_provider_default(monkeypatch):
    """A custom model stays on the primary provider; fallback uses Gemini's own default."""
    from clipper import api_pool, secrets

    cfg = SimpleNamespace(ai=SimpleNamespace(
        openai_model="custom-groq-model-id",
        openai_vision_model="custom-groq-vision-id",
        frames=True,
        timeout_seconds=5,
        allow_provider_fallback=True,
    ))
    keys = {
        "groq": ["FAKE_GROQ_PRIMARY_KEY"],
        "gemini": ["FAKE_GEMINI_FALLBACK_KEY"],
    }
    attempts = []

    monkeypatch.setattr(ai, "active_backend", lambda cfg: "groq")
    monkeypatch.setattr(ai, "api_key", lambda: None)
    monkeypatch.setattr(ai, "provider_base_url",
                        lambda provider, cfg: {
                            "groq": "https://fake-groq.invalid/v1",
                            "gemini": "https://fake-gemini.invalid/v1",
                        }.get(provider, ""))
    monkeypatch.setattr(ai, "provider_key", lambda provider: (keys.get(provider) or [None])[0])
    monkeypatch.setattr(api_pool, "keys_for", lambda provider, *args: keys.get(provider, []))
    monkeypatch.setattr(secrets, "prime", lambda *args, **kwargs: None)
    monkeypatch.setattr(secrets, "_remember", lambda *args, **kwargs: None)

    def fake_http(url, method, body, key, timeout):
        provider = "groq" if "groq" in url else "gemini"
        attempts.append((provider, key, body["model"]))
        if provider == "groq":
            raise RuntimeError("HTTP 429: quota exceeded")
        return {"choices": [{"message": {"content": '{"score": 9}'}}]}

    monkeypatch.setattr(ai, "_http_json", fake_http)

    assert ai.openai_models(cfg, "groq") == (
        "custom-groq-model-id", "custom-groq-vision-id"
    )
    assert ai.openai_models(cfg, "gemini", use_provider_default=True) == (
        "gemini-2.5-flash", "gemini-2.5-flash"
    )
    assert ai.run_claude(cfg, "test prompt") == {"score": 9}
    assert attempts == [
        ("groq", "FAKE_GROQ_PRIMARY_KEY", "custom-groq-model-id"),
        ("gemini", "FAKE_GEMINI_FALLBACK_KEY", "gemini-2.5-flash"),
    ]

def test_cross_provider_fallback_is_disabled_by_default():
    from types import SimpleNamespace

    cfg = SimpleNamespace(ai=SimpleNamespace(
        openai_model="", openai_vision_model="", frames=True,
        allow_provider_fallback=False,
    ))
    with mock.patch.object(ai, "active_backend", return_value="api"), \
         mock.patch.object(ai, "api_key", return_value="FAKE_ANTHROPIC_KEY"), \
         mock.patch.object(ai, "_run_api",
                           side_effect=RuntimeError("Anthropic rate limit or spending limit reached")) as primary, \
         mock.patch.object(ai, "provider_base_url") as other_provider_url:
        try:
            ai.run_claude(cfg, "private prompt")
            assert False, "expected primary-provider error"
        except RuntimeError as error:
            assert "rate limit" in str(error).lower()
    primary.assert_called_once()
    other_provider_url.assert_not_called()


def test_cross_provider_fallback_setting_is_present_in_defaults():
    from clipper.config import DEFAULTS

    assert DEFAULTS["ai"]["allow_provider_fallback"] is False

