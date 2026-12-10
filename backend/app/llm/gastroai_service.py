"""Private Ollama adapter for the GastroAI patient experience."""
from __future__ import annotations

from urllib.parse import urlparse

import httpx

from ..config import get_settings

_LOCAL_HOSTS = {
    "localhost",
    "127.0.0.1",
    "::1",
    "host.docker.internal",
    "ollama",
}


class GastroAIUnavailable(RuntimeError):
    pass


def _base_url() -> str:
    url = get_settings().ollama_base_url.rstrip("/")
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise GastroAIUnavailable("gastroai_invalid_endpoint")
    if parsed.scheme != "https" and parsed.hostname.lower() not in _LOCAL_HOSTS:
        raise GastroAIUnavailable("gastroai_https_required")
    return url


def _external_endpoint(settings, base_url: str) -> bool:
    hostname = urlparse(base_url).hostname
    return settings.ollama_external_endpoint or hostname not in _LOCAL_HOSTS


def _external_provider_blocked(settings, base_url: str) -> bool:
    return (
        settings.data_mode == "real"
        and _external_endpoint(settings, base_url)
        and not settings.external_llm_phi_allowed
    )


def available() -> bool:
    settings = get_settings()
    try:
        base_url = _base_url()
        if _external_provider_blocked(settings, base_url):
            return False
        response = httpx.get(f"{base_url}/api/tags", timeout=2)
        response.raise_for_status()
        models = response.json().get("models", [])
    except (httpx.HTTPError, GastroAIUnavailable, ValueError, TypeError):
        return False
    return any(
        isinstance(model, dict) and model.get("name") == settings.ollama_model
        for model in models
    )


def chat(messages: list[dict[str, str]]) -> str:
    settings = get_settings()
    try:
        base_url = _base_url()
        if _external_provider_blocked(settings, base_url):
            raise GastroAIUnavailable("gastroai_external_provider_blocked")
        request_payload = {
            "model": settings.ollama_model,
            "messages": messages,
            "stream": False,
            "options": {"num_predict": 1200},
        }
        response = httpx.post(
            f"{base_url}/api/chat",
            json=request_payload,
            timeout=settings.ollama_timeout,
        )
        response.raise_for_status()
        payload = response.json()
    except GastroAIUnavailable:
        raise
    except httpx.TimeoutException as exc:
        raise GastroAIUnavailable("gastroai_timeout") from exc
    except httpx.HTTPError as exc:
        raise GastroAIUnavailable("gastroai_unreachable") from exc
    except (ValueError, TypeError) as exc:
        raise GastroAIUnavailable("gastroai_invalid_response") from exc

    message = payload.get("message") if isinstance(payload, dict) else None
    content = message.get("content") if isinstance(message, dict) else None
    if not isinstance(content, str) or not content.strip():
        raise GastroAIUnavailable("gastroai_empty_response")
    return content.strip()
