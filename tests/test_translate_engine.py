"""Tests for core.translate_engine (previously uncovered), all mocked."""
from core import translate_engine


def test_detect_language_empty_text():
    code, provider, err = translate_engine.detect_language("   ")
    assert code == "id"
    assert err == "Text is empty"


def test_detect_language_valid_code(monkeypatch):
    monkeypatch.setattr(
        translate_engine, "chat_completion",
        lambda s, u, temperature=0.1: ("en", "Groq", None),
    )
    code, provider, err = translate_engine.detect_language("Hello world")
    assert code == "en"
    assert provider == "Groq"
    assert err is None


def test_detect_language_fallback_when_garbage(monkeypatch):
    monkeypatch.setattr(
        translate_engine, "chat_completion",
        lambda s, u, temperature=0.1: ("!!!", "OpenRouter", None),
    )
    code, _, err = translate_engine.detect_language("Halo")
    assert code == "id"
    assert err is None


def test_translate_text_strips_code_block(monkeypatch):
    monkeypatch.setattr(
        translate_engine, "chat_completion",
        lambda s, u, temperature=0.3: ("```\nHalo dunia\n```", "Groq", None),
    )
    result, provider, err = translate_engine.translate_text("Hello world", "id")
    assert result == "Halo dunia"
    assert provider == "Groq"


def test_translate_text_empty_returns_same():
    result, provider, err = translate_engine.translate_text("", "id")
    assert result == ""
    assert err == "Text is empty"


def test_translate_text_error_keeps_original(monkeypatch):
    monkeypatch.setattr(
        translate_engine, "chat_completion",
        lambda s, u, temperature=0.3: (None, None, "gagal"),
    )
    result, provider, err = translate_engine.translate_text("Bisa", "en")
    assert result == "Bisa"
    assert err == "gagal"