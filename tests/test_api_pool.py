"""Tests for provider-scoped API key pools and retry rotation."""
from __future__ import annotations

import os
from unittest import mock

import pytest

from clipper import api_pool


def test_keys_for_merges_stored_multi_env_and_legacy(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEYS", "pool-a, pool-b\npool-a")
    monkeypatch.setenv("GROQ_API_KEY", "legacy-env")
    with mock.patch.object(api_pool.secrets, "get", return_value='["stored-a", "stored-b"]'):
        keys = api_pool.keys_for("groq", "legacy-single", "GROQ_API_KEY")
    assert keys == ["stored-a", "stored-b", "pool-a", "pool-b", "legacy-env", "legacy-single"]


def test_add_key_persists_without_exposing_key():
    with mock.patch.object(api_pool, "stored_keys", return_value=["existing"]), \
         mock.patch.object(api_pool.secrets, "set") as save, \
         mock.patch.object(api_pool.secrets, "_remember"):
        count = api_pool.add_key("groq", "new-secret-key")
    assert count == 2
    save.assert_called_once()
    assert "new-secret-key" in save.call_args.args[1]


def test_stored_keys_returns_only_the_editable_pool_keys():
    raw = '["pool-one", "pool-two", "pool-one"]'
    with mock.patch.object(api_pool.secrets, "get", return_value=raw):
        assert api_pool.stored_keys("groq") == ["pool-one", "pool-two"]


def test_move_key_changes_saved_priority_and_resets_round_robin():
    saved = {"api_pool:groq": '["first-key", "second-key", "third-key"]'}

    def get_secret(name):
        return saved.get(name)

    def set_secret(name, value):
        saved[name] = value

    api_pool._NEXT["groq"] = 2
    with mock.patch.object(api_pool.secrets, "get", side_effect=get_secret), \
         mock.patch.object(api_pool.secrets, "set", side_effect=set_secret):
        assert api_pool.move_key("groq", 2, "up") == 3
        assert api_pool.stored_keys("groq") == ["first-key", "third-key", "second-key"]
    assert "groq" not in api_pool._NEXT


def test_move_key_rejects_invalid_direction_and_boundary():
    saved = {"api_pool:groq": '["only-key"]'}
    with mock.patch.object(api_pool.secrets, "get", side_effect=lambda name: saved.get(name)), \
         mock.patch.object(api_pool.secrets, "set"):
        with pytest.raises(ValueError, match="direction"):
            api_pool.move_key("groq", 0, "left")
        with pytest.raises(IndexError, match="boundary"):
            api_pool.move_key("groq", 0, "up")


def test_key_labels_do_not_return_full_key():
    with mock.patch.object(api_pool, "keys_for", return_value=["abcdefgh1234"]):
        labels = api_pool.key_labels("groq")
    assert labels == ["Key 1 (…1234)"]
    assert "abcdefgh1234" not in str(labels)


def test_rotation_retries_retryable_error_and_returns_next_key():
    calls = []

    def request(key):
        calls.append(key)
        if key == "bad":
            raise RuntimeError("HTTP 429: quota exceeded")
        return "success"

    assert api_pool.call_with_rotation("groq-test", ["bad", "good"], request) == "success"
    assert calls == ["bad", "good"]


def test_rotation_does_not_retry_bad_request():
    calls = []

    def request(key):
        calls.append(key)
        raise RuntimeError("HTTP 400: invalid model")

    with pytest.raises(RuntimeError, match="HTTP 400"):
        api_pool.call_with_rotation("groq-test-400", ["one", "two"], request)
    assert calls == ["one"]


def test_rotation_starts_at_next_key_on_next_request():
    calls = []
    api_pool._NEXT.pop("round-robin-test", None)
    assert api_pool.call_with_rotation("round-robin-test", ["a", "b"], lambda k: calls.append(k) or k) == "a"
    assert api_pool.call_with_rotation("round-robin-test", ["a", "b"], lambda k: calls.append(k) or k) == "b"
    assert calls == ["a", "b"]


def test_retryable_error_recognises_anthropic_quota_message():
    assert api_pool.retryable_error(RuntimeError("Anthropic rate limit or spending limit reached"))


def test_retryable_error_does_not_retry_bad_request():
    assert not api_pool.retryable_error(RuntimeError("HTTP 400: invalid model"))
