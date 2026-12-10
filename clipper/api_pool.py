"""Provider-scoped API key pools with round-robin selection and safe retry.

Keys are stored in the existing secret backend. Optional *_API_KEYS environment
variables accept comma- or newline-separated keys. Existing single-key settings
and environment variables remain supported.
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
from collections.abc import Callable, Iterable
from typing import TypeVar

from . import secrets

T = TypeVar("T")
_LOCK = threading.RLock()
_NEXT: dict[str, int] = {}
_SECRET_PREFIX = "api_pool:"


def _normalise(values: Iterable[str | None]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for value in values:
        if not value:
            continue
        for item in str(value).replace("\r", "\n").replace(",", "\n").splitlines():
            key = item.strip()
            if key and key not in seen:
                seen.add(key)
                out.append(key)
    return out


def _check_provider(provider: str) -> None:
    if not provider or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789_-" for c in provider):
        raise ValueError("invalid provider name")


def stored_keys(provider: str) -> list[str]:
    """Return only keys saved in this provider's editable pool."""
    _check_provider(provider)
    raw = secrets.get(_SECRET_PREFIX + provider)
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        return []
    if not isinstance(data, list):
        return []
    return _normalise(x for x in data if isinstance(x, str))


def keys_for(provider: str, legacy_key: str | None = None, env_name: str | None = None) -> list[str]:
    """Return unique keys in pool, multi-key env, legacy env, then legacy-store order."""
    _check_provider(provider)
    stored = stored_keys(provider)
    multi_env = os.environ.get(provider.upper().replace("-", "_") + "_API_KEYS", "")
    legacy_env = os.environ.get(env_name or "", "")
    return _normalise([*stored, multi_env, legacy_env, legacy_key])


def add_key(provider: str, key: str) -> int:
    """Add a key to the editable pool without returning key material."""
    _check_provider(provider)
    if not isinstance(key, str) or not key.strip():
        raise ValueError("API key cannot be empty")
    candidate = key.strip()
    with _LOCK:
        current = stored_keys(provider)
        if candidate not in current:
            current.append(candidate)
            secrets.set(_SECRET_PREFIX + provider, json.dumps(current))
        secrets._remember(candidate)
        return len(current)


def fingerprint(key: str) -> str:
    """Short one-way id of a key, used to be sure a Remove click targets the key the person saw."""
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:10]


def tail(key: str | None) -> str:
    """Last four characters of a key for display; empty for short values so nothing meaningful leaks."""
    return key[-4:] if key and len(key) >= 8 else ""


def remove_key(provider: str, index: int, expect_fp: str | None = None) -> int:
    """Remove a key by its zero-based position in the stored pool.

    When expect_fp is given the key at that position must match it; otherwise the list changed
    since the person looked at it (another tab, another edit) and nothing is removed.
    """
    _check_provider(provider)
    if isinstance(index, bool) or not isinstance(index, int):
        raise ValueError("key index must be a whole number")
    with _LOCK:
        current = stored_keys(provider)
        if index < 0 or index >= len(current):
            raise IndexError("API key index does not exist")
        if expect_fp is not None and fingerprint(current[index]) != expect_fp:
            raise ValueError("The key list changed. Refresh the page and try again.")
        current.pop(index)
        if current:
            secrets.set(_SECRET_PREFIX + provider, json.dumps(current))
        else:
            secrets.delete(_SECRET_PREFIX + provider)
        _NEXT.pop(provider, None)
        return len(current)


def move_key(provider: str, index: int, direction: str) -> int:
    """Move one stored key up or down in the provider's priority order."""
    _check_provider(provider)
    if isinstance(index, bool) or not isinstance(index, int):
        raise ValueError("key index must be a whole number")
    if direction not in ("up", "down"):
        raise ValueError("direction must be 'up' or 'down'")
    with _LOCK:
        current = stored_keys(provider)
        if index < 0 or index >= len(current):
            raise IndexError("API key index does not exist")
        target = index - 1 if direction == "up" else index + 1
        if target < 0 or target >= len(current):
            raise IndexError("key is already at that priority boundary")
        current[index], current[target] = current[target], current[index]
        secrets.set(_SECRET_PREFIX + provider, json.dumps(current))
        _NEXT.pop(provider, None)
        return len(current)


def key_labels(provider: str, legacy_key: str | None = None, env_name: str | None = None) -> list[str]:
    """Safe key labels; never return key material."""
    return [f"Key {i + 1} (…{key[-4:]})" if len(key) >= 4 else f"Key {i + 1}"
            for i, key in enumerate(keys_for(provider, legacy_key, env_name))]


def _start(provider: str, count: int) -> int:
    with _LOCK:
        start = _NEXT.get(provider, 0) % count
        _NEXT[provider] = (start + 1) % count
        return start


def retryable_error(error: BaseException) -> bool:
    """Retry auth, quota/rate-limit, and transient server failures; not bad requests."""
    status = getattr(error, "status_code", None)
    if status is None:
        status = getattr(getattr(error, "response", None), "status_code", None)
    if status is None:
        import re
        match = re.search(r"HTTP\s+(401|403|408|409|425|429|5\d\d)", str(error), re.I)
        status = int(match.group(1)) if match else None
    message = str(error).lower()
    if any(term in message for term in ("rate limit", "quota exceeded", "spending limit", "temporarily unavailable",
                                         "rejected the api key", "authentication failed")):
        return True
    return status in (401, 403, 408, 409, 425, 429) or (isinstance(status, int) and 500 <= status <= 599)


def call_with_rotation(provider: str, keys: list[str], call: Callable[[str | None], T],
                       should_retry: Callable[[BaseException], bool] = retryable_error,
                       *, on_success: Callable[[str | None], None] | None = None) -> T:
    """Try each available key at most once; preserve the last provider error.

    on_success, when given, receives the key that produced the answer (used by Test AI to say which one).
    """
    if not keys:
        result = call(None)
        if on_success:
            on_success(None)
        return result
    start = _start(provider, len(keys))
    ordered = keys[start:] + keys[:start]
    last: BaseException | None = None
    for index, key in enumerate(ordered):
        try:
            result = call(key)
        except Exception as error:
            last = error
            if index == len(ordered) - 1 or not should_retry(error):
                raise
            continue
        if on_success:   # outside the try: a reporting hiccup must never count as a failed key
            on_success(key)
        return result
    assert last is not None
    raise last
