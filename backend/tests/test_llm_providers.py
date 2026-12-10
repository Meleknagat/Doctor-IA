from __future__ import annotations

import httpx


def test_medgemma_requires_configured_matching_local_runtime(monkeypatch):
    from app.llm.providers import MedGemmaProvider

    calls = []

    def fake_get(url, headers, timeout):
        calls.append((url, headers, timeout))
        return httpx.Response(
            200,
            json={"data": [{"id": "medgemma-2-e4b-it"}]},
            request=httpx.Request("GET", url),
        )

    monkeypatch.setattr("app.llm.providers.httpx.get", fake_get)
    unconfigured = MedGemmaProvider("", "", "medgemma-2-e4b-it")
    assert unconfigured.available() is False
    assert calls == []

    provider = MedGemmaProvider(
        "http://localhost:9379",
        "",
        "medgemma-2-e4b-it",
    )
    assert provider.external is False
    assert provider.available() is True
    assert calls[0][0] == "http://localhost:9379/v1/models"

    missing_model = MedGemmaProvider(
        "http://localhost:9379",
        "",
        "another-model",
    )
    assert missing_model.available() is False


def test_medgemma_text_chat_uses_configured_openai_compatible_runtime(monkeypatch):
    from app.llm.providers import MedGemmaProvider

    requests = []

    def fake_post(url, json, headers, timeout):
        requests.append((url, json, headers, timeout))
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "Text-only model response"}}]},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr("app.llm.providers.httpx.post", fake_post)
    provider = MedGemmaProvider(
        "http://localhost:9379",
        "local-runtime-key",
        "medgemma-2-e4b-it",
    )

    assert provider.chat("system instructions", "synthetic input") == "Text-only model response"
    url, payload, headers, _ = requests[0]
    assert url == "http://localhost:9379/v1/chat/completions"
    assert payload["model"] == "medgemma-2-e4b-it"
    assert payload["messages"] == [
        {"role": "system", "content": "system instructions"},
        {"role": "user", "content": "synthetic input"},
    ]
    assert headers == {"Authorization": "Bearer local-runtime-key"}


def test_medgemma_remote_runtime_is_covered_by_external_phi_guard(monkeypatch):
    import pytest

    from app.config import get_settings
    from app.llm.providers import MedGemmaProvider, PrivacyGuardError, guard_phi

    settings = get_settings()
    monkeypatch.setattr(settings, "data_mode", "real")
    monkeypatch.setattr(settings, "external_llm_phi_allowed", False)
    remote = MedGemmaProvider(
        "https://model.example.test",
        "",
        "medgemma-2-e4b-it",
    )
    assert remote.external is True
    with pytest.raises(PrivacyGuardError):
        guard_phi(remote)


def test_get_llm_selects_optional_medgemma_adapter(monkeypatch):
    from app.config import get_settings
    from app.llm.providers import MedGemmaProvider, get_llm

    settings = get_settings()
    monkeypatch.setattr(settings, "llm_provider", "medgemma")
    monkeypatch.setattr(settings, "medgemma_url", "http://localhost:9379")
    monkeypatch.setattr(settings, "medgemma_api_key", "")
    monkeypatch.setattr(settings, "medgemma_model", "medgemma-2-e4b-it")

    provider = get_llm()
    assert isinstance(provider, MedGemmaProvider)
    assert provider.model == "medgemma-2-e4b-it"
