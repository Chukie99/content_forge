"""Tests for core.secure_store (previously uncovered), using monkeypatched
keyring so no OS vault is touched."""
import pytest

from core import secure_store
from core.db import get_connection


@pytest.fixture(autouse=True)
def _disable_keyring(monkeypatch):
    """Force secure_store to fall back to the settings table."""
    monkeypatch.setattr(secure_store, "_keyring_available", False)
    monkeypatch.setattr(secure_store, "_is_keyring_available", lambda: False)
    yield


def test_secure_get_nonsensitive_uses_settings(tmp_path, monkeypatch):
    monkeypatch.setattr(secure_store, "get_setting", lambda k: "nilai")
    assert secure_store.secure_get("theme") == "nilai"


def test_secure_set_nonsensitive_uses_settings(tmp_path, monkeypatch):
    written = {}
    monkeypatch.setattr(secure_store, "set_setting", lambda k, v: written.update({k: v}))
    secure_store.secure_set("theme", "light")
    assert written == {"theme": "light"}


def test_secure_set_sensitive_falls_back_to_plaintext(monkeypatch):
    written = {}
    monkeypatch.setattr(secure_store, "set_setting", lambda k, v: written.update({k: v}))
    secure_store.secure_set("openrouter_api_key", "sk-test")
    assert written == {"openrouter_api_key": "sk-test"}


def test_secure_get_sensitive_returns_plaintext_fallback(monkeypatch):
    monkeypatch.setattr(secure_store, "get_setting", lambda k: "fallback-key")
    assert secure_store.secure_get("pexels_api_key") == "fallback-key"


def test_migrate_keys_to_keyring_returns_zero_when_no_keyring():
    assert secure_store.migrate_keys_to_keyring() == 0


def test_sensitive_keys_include_youtube_and_elevenlabs():
    keys = secure_store._SENSITIVE_KEYS
    # Regression: previously missing -> credentials stored in plaintext.
    assert "youtube_credentials" in keys
    assert "tts_elevenlabs_api_key" in keys