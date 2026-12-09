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
