"""Tests for core.ai_client (previously uncovered) using only mocks."""
from core import ai_client


def test_has_api_key_false_when_all_empty(monkeypatch):
    monkeypatch.setattr(ai_client, "secure_get", lambda k: "")
    assert ai_client.has_api_key() is False


def test_has_api_key_true_when_one_present(monkeypatch):
    def fake(key):
        return "k" if key == "openrouter_api_key" else ""
    monkeypatch.setattr(ai_client, "secure_get", fake)
    assert ai_client.has_api_key() is True


def test_get_provider_order_prefers_default_first(monkeypatch):
    monkeypatch.setattr(ai_client, "secure_get", lambda k: "groq" if k == "default_provider" else None)
    order = ai_client._get_provider_order()
    assert order[0] == "groq"
    assert len(order) == len(ai_client.PROVIDERS)


def test_chat_completion_uses_next_provider_when_first_fails(monkeypatch):
    monkeypatch.setattr(ai_client, "secure_get", lambda k: "openrouter" if k == "default_provider" else None)
    calls = []

    def fake_call(pk, messages, temp, ntoken):
        calls.append(pk)
        if pk == "openrouter":
            return None, "OpenRouter: HTTP 500"
        return {"choices": [{"message": {"content": "hasil dari groq"}}]}, None

    monkeypatch.setattr(ai_client, "_call_api", fake_call)
    content, provider, err = ai_client.chat_completion("sys", "usr")
    assert content == "hasil dari groq"
    assert provider == "Groq"
    assert err is None
    assert calls[0] == "openrouter"


def test_chat_completion_returns_aggregated_errors_when_all_fail(monkeypatch):
    monkeypatch.setattr(ai_client, "secure_get", lambda k: "openrouter" if k == "default_provider" else None)
    monkeypatch.setattr(
        ai_client, "_call_api", lambda pk, s, t, n: (None, f"{pk}: gagal")
    )
    content, provider, err = ai_client.chat_completion("sys", "usr")
    assert content is None
    assert provider is None
    assert "gagal" in err


def test_call_api_missing_key(monkeypatch):
    monkeypatch.setattr(ai_client, "secure_get", lambda k: None)
    result, err = ai_client._call_api("openai", [{"role": "user", "content": "x"}])
    assert result is None
    assert "belum diisi" in err