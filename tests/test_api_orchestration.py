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


def test_anthropic_quota_failure_falls_back_to_configured_groq():
    cfg = SimpleNamespace(ai=SimpleNamespace(openai_model="", openai_vision_model="", frames=True))
    with mock.patch.object(ai, "active_backend", return_value="api"), \
         mock.patch.object(ai, "api_key", return_value="anthropic-key"), \
         mock.patch.object(ai, "_run_api", side_effect=RuntimeError("Anthropic rate limit or spending limit reached")), \
         mock.patch.object(ai, "provider_base_url", return_value="https://api.groq.com/openai/v1"), \
         mock.patch.object(ai, "provider_key", side_effect=lambda p: "groq-key" if p == "groq" else None), \
         mock.patch.object(ai, "openai_models", side_effect=lambda cfg, p: ("llama-3.3-70b-versatile", "") if p == "groq" else ("", "")), \
         mock.patch.object(ai, "_run_openai", return_value={"score": 8}) as run_openai, \
         mock.patch("clipper.api_pool.keys_for", return_value=["groq-key"]):
        result = ai.run_claude(cfg, "prompt")
    assert result == {"score": 8}
    run_openai.assert_called_once_with(cfg, "groq", "prompt", None, False)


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
                        lambda cfg, provider: ("llama-3.3-70b-versatile", "") if provider == "groq" else ("", ""))
    monkeypatch.setattr(ai, "_http_json", http_json)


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
        openai_model="", openai_vision_model="", frames=True, timeout_seconds=5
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

