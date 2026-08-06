"""Tests for core.script_engine (previously uncovered)."""
from unittest import mock

from core import script_engine


def test_build_user_prompt_short_form_includes_topic_and_style():
    prompt = script_engine._build_user_prompt(
        "Judul", "ringkas", "alasan", "Edukatif", video_mode="shorts"
    )
    assert "Topik: Judul" in prompt
    assert "Ringkasan: ringkas" in prompt
    assert "Instruksi gaya" in prompt
    assert "[CHAPTER" not in prompt


def test_build_user_prompt_custom_style_overrides_instructions():
    prompt = script_engine._build_user_prompt(
        "Judul", "", "", "Custom", custom_style="Gunakan bahasa santai", video_mode="shorts"
    )
    assert "Gunakan bahasa santai" in prompt
    assert "Gunakan gaya penuh misteri" not in prompt


def test_build_user_prompt_long_form_includes_chapters():
    prompt = script_engine._build_user_prompt(
        "Judul", "s", "r", "Misteri", video_mode="long",
        chapters=["Bab Satu", "Bab Dua"],
    )
    assert "[CHAPTER 1" in prompt or "Bab Satu, Bab Dua" in prompt
    assert "8-15" in prompt


def test_generate_script_short_form(monkeypatch):
    def fake_chat(system, user, temperature=0.7, max_tokens=4096):
        return "Naskah hasil.", "OpenRouter", None

    monkeypatch.setattr(script_engine, "chat_completion", fake_chat)
    script, provider, err = script_engine.generate_script("T", "S", "R", "Dramatis")
    assert script == "Naskah hasil."
    assert provider == "OpenRouter"
    assert err is None


def test_generate_script_error_propagates(monkeypatch):
    monkeypatch.setattr(
        script_engine,
        "chat_completion",
        lambda *a, **k: (None, None, "API key belum diisi"),
    )
    script, provider, err = script_engine.generate_script("T", "S", "R", "Misteri")
    assert script is None
    assert err == "API key belum diisi"


def test_save_script_to_db_increments_version(monkeypatch):
    monkeypatch.setattr(
        script_engine, "get_script_versions", lambda tid: [{"version": 3}]
    )
    saved = {}
    monkeypatch.setattr(
        script_engine, "save_script", lambda data: saved.update(data) or 7
    )
    result = script_engine.save_script_to_db(1, "Misteri", "konten")
    assert result == 7
    assert saved["version"] == 4
    assert saved["char_count"] == len("konten")


def test_save_script_to_db_first_version(monkeypatch):
    monkeypatch.setattr(script_engine, "get_script_versions", lambda tid: [])
    saved = {}
    monkeypatch.setattr(
        script_engine, "save_script", lambda data: saved.update(data) or 1
    )
    script_engine.save_script_to_db(2, "Edukatif", "abc")
    assert saved["version"] == 1