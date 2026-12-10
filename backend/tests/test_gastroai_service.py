from __future__ import annotations

import httpx
import pytest


def test_ollama_chat_keeps_messages_and_uses_configured_model(monkeypatch):
    from app.config import get_settings
    from app.llm.gastroai_service import chat

    settings = get_settings()
    monkeypatch.setattr(settings, "ollama_base_url", "http://localhost:11434")
    monkeypatch.setattr(settings, "ollama_model", "gastro-ai:latest")
    captured = []

    def fake_post(url, json, timeout):
        captured.append((url, json, timeout))
        return httpx.Response(
            200,
            json={"message": {"content": "GastroAI test answer."}},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr("app.llm.gastroai_service.httpx.post", fake_post)
    messages = [{"role": "user", "content": "synthetic input"}]

    assert chat(messages) == "GastroAI test answer."
    url, payload, timeout = captured[0]
    assert url == "http://localhost:11434/api/chat"
    assert payload["model"] == "gastro-ai:latest"
    assert payload["messages"] == messages
    assert all(message["role"] != "system" for message in payload["messages"])
    assert payload["stream"] is False
    assert payload["options"]["num_predict"] == 1200
    assert timeout == settings.ollama_timeout


def test_real_data_blocks_external_ollama_without_explicit_privacy_override(
    monkeypatch,
):
    from app.config import get_settings
    from app.llm.gastroai_service import GastroAIUnavailable, chat

    settings = get_settings()
    monkeypatch.setattr(settings, "data_mode", "real")
    monkeypatch.setattr(settings, "external_llm_phi_allowed", False)
    monkeypatch.setattr(settings, "ollama_base_url", "https://model.example.test")

    def unexpected_post(*_args, **_kwargs):
        raise AssertionError("Patient message must not be sent to a blocked provider.")

    monkeypatch.setattr("app.llm.gastroai_service.httpx.post", unexpected_post)
    with pytest.raises(GastroAIUnavailable, match="gastroai_external_provider_blocked"):
        chat([{"role": "user", "content": "synthetic input"}])


def test_real_data_blocks_loopback_ssh_tunnel_without_privacy_override(monkeypatch):
    from app.config import get_settings
    from app.llm.gastroai_service import GastroAIUnavailable, chat

    settings = get_settings()
    monkeypatch.setattr(settings, "data_mode", "real")
    monkeypatch.setattr(settings, "external_llm_phi_allowed", False)
    monkeypatch.setattr(settings, "ollama_external_endpoint", True)
    monkeypatch.setattr(settings, "ollama_base_url", "http://localhost:11434")

    def unexpected_post(*_args, **_kwargs):
        raise AssertionError("Patient message must not be sent through a remote SSH tunnel.")

    monkeypatch.setattr("app.llm.gastroai_service.httpx.post", unexpected_post)
    with pytest.raises(GastroAIUnavailable, match="gastroai_external_provider_blocked"):
        chat([{"role": "user", "content": "synthetic input"}])


def test_insecure_remote_ollama_endpoint_is_rejected(monkeypatch):
    from app.config import get_settings
    from app.llm.gastroai_service import GastroAIUnavailable, chat

    settings = get_settings()
    monkeypatch.setattr(settings, "data_mode", "synthetic")
    monkeypatch.setattr(settings, "ollama_base_url", "http://model.example.test")

    def unexpected_post(*_args, **_kwargs):
        raise AssertionError("Insecure remote Ollama endpoints must not be called.")

    monkeypatch.setattr("app.llm.gastroai_service.httpx.post", unexpected_post)
    with pytest.raises(GastroAIUnavailable, match="gastroai_https_required"):
        chat([{"role": "user", "content": "synthetic input"}])
