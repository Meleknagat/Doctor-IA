"""Modular LLM providers. The platform works with provider "none"; LLMs only enrich.

Privacy guard: external providers (Gemini, remote OpenAI-compatible) are refused when
DATA_MODE=real unless EXTERNAL_LLM_PHI_ALLOWED=true (which requires a signed DPA and a lawful
transfer basis). Gemini's free tier may use prompts to improve Google products: never use it
with real patient data.
"""
from __future__ import annotations

import json
import logging
from typing import Any
from urllib.parse import urlparse

import httpx

from ..config import get_settings

log = logging.getLogger("medverse.llm")


class LLMUnavailable(RuntimeError):
    pass


class PrivacyGuardError(RuntimeError):
    pass


def _is_local(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return host in {"localhost", "127.0.0.1", "::1", "ollama", "host.docker.internal"} or host.endswith(".local")


class LLMProvider:
    name = "none"
    external = False

    def available(self) -> bool:
        return False

    def chat(self, system: str, user: str, schema: dict | None = None, temperature: float = 0.2, timeout: float = 45.0) -> str:
        raise LLMUnavailable("no LLM provider configured")

    def chat_json(self, system: str, user: str, schema: dict, **kw) -> dict:
        raw = self.chat(system, user, schema=schema, **kw)
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            start, end = raw.find("{"), raw.rfind("}")
            if start >= 0 and end > start:
                return json.loads(raw[start : end + 1])
            raise


class NoneProvider(LLMProvider):
    pass


class OllamaProvider(LLMProvider):
    name = "ollama"

    def __init__(self, url: str, model: str) -> None:
        self.url, self.model = url.rstrip("/"), model
        self.external = not _is_local(url)

    def available(self) -> bool:
        try:
            r = httpx.get(f"{self.url}/api/tags", timeout=1.5)
            return r.status_code == 200 and any(m.get("name", "").startswith(self.model.split(":")[0]) for m in r.json().get("models", []))
        except httpx.HTTPError:
            return False

    def chat(self, system, user, schema=None, temperature=0.2, timeout=45.0):
        body: dict[str, Any] = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "stream": False,
            "options": {"temperature": temperature},
        }
        if schema:
            body["format"] = schema
        try:
            r = httpx.post(f"{self.url}/api/chat", json=body, timeout=timeout)
            r.raise_for_status()
        except httpx.HTTPError as e:
            raise LLMUnavailable(str(e)) from e
        return r.json()["message"]["content"]


class OpenAICompatProvider(LLMProvider):
    """Any OpenAI-compatible server: llama.cpp server, vLLM, LM Studio, or a hosted API."""

    name = "openai_compat"

    def __init__(self, url: str, key: str, model: str) -> None:
        self.url, self.key, self.model = url.rstrip("/"), key, model
        self.external = not _is_local(url)

    def available(self) -> bool:
        return bool(self.url)

    def chat(self, system, user, schema=None, temperature=0.2, timeout=45.0):
        body: dict[str, Any] = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "temperature": temperature,
        }
        if schema:
            body["response_format"] = {"type": "json_schema", "json_schema": {"name": "out", "schema": schema}}
        headers = {"Authorization": f"Bearer {self.key}"} if self.key else {}
        try:
            r = httpx.post(f"{self.url}/v1/chat/completions", json=body, headers=headers, timeout=timeout)
            r.raise_for_status()
        except httpx.HTTPError as e:
            raise LLMUnavailable(str(e)) from e
        return r.json()["choices"][0]["message"]["content"]


class MedGemmaProvider(OpenAICompatProvider):
    """Text-only MedGemma endpoint using a configured OpenAI-compatible runtime."""

    name = "medgemma"

    def available(self) -> bool:
        if not self.url:
            return False
        headers = {"Authorization": f"Bearer {self.key}"} if self.key else {}
        try:
            response = httpx.get(
                f"{self.url}/v1/models",
                headers=headers,
                timeout=1.5,
            )
            response.raise_for_status()
            payload = response.json()
        except (httpx.HTTPError, ValueError, TypeError):
            return False
        if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
            return False
        return any(
            isinstance(model, dict) and model.get("id") == self.model
            for model in payload["data"]
        )


class GeminiProvider(LLMProvider):
    name = "gemini"
    external = True

    def __init__(self, key: str, model: str) -> None:
        self.key, self.model = key, model if model.startswith("gemini") else "gemini-2.5-flash"

    def available(self) -> bool:
        return bool(self.key)

    def chat(self, system, user, schema=None, temperature=0.2, timeout=45.0):
        body: dict[str, Any] = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {"temperature": temperature},
        }
        if schema:
            body["generationConfig"]["responseMimeType"] = "application/json"
        try:
            r = httpx.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent",
                headers={"x-goog-api-key": self.key},
                json=body,
                timeout=timeout,
            )
            r.raise_for_status()
        except httpx.HTTPError as e:
            raise LLMUnavailable(str(e)) from e
        return r.json()["candidates"][0]["content"]["parts"][0]["text"]


def get_llm() -> LLMProvider:
    s = get_settings()
    if s.llm_provider == "ollama":
        return OllamaProvider(s.ollama_url, s.llm_model)
    if s.llm_provider == "openai_compat":
        return OpenAICompatProvider(s.openai_compat_url, s.openai_compat_key, s.llm_model)
    if s.llm_provider == "medgemma":
        return MedGemmaProvider(s.medgemma_url, s.medgemma_api_key, s.medgemma_model)
    if s.llm_provider == "gemini":
        return GeminiProvider(s.gemini_api_key, s.llm_model)
    return NoneProvider()


def guard_phi(provider: LLMProvider) -> None:
    """Raise if sending patient data to this provider would break the privacy policy."""
    s = get_settings()
    if provider.external and s.data_mode == "real" and not s.external_llm_phi_allowed:
        raise PrivacyGuardError(
            f"Provider '{provider.name}' is external; real patient data may not be sent to it "
            "(set EXTERNAL_LLM_PHI_ALLOWED only with a DPA and a lawful transfer basis)."
        )


def safe_llm() -> LLMProvider | None:
    """Return a usable provider that passes the privacy guard, or None."""
    p = get_llm()
    if isinstance(p, NoneProvider):
        return None
    try:
        guard_phi(p)
    except PrivacyGuardError as e:
        log.warning("llm blocked by privacy guard: %s", e)
        return None
    return p if p.available() else None
