"""Configurable AI provider interface for local Ollama and optional hosted endpoints."""

from __future__ import annotations

import json
import re
from typing import Any, Protocol

import requests

from n01.config import LLMConfig
from n01.llm.ollama_client import OllamaClient


class LLMProvider(Protocol):
    """Abstract interface for AI inference providers."""

    def is_running(self) -> bool: ...
    def is_model_available(self, model_name: str | None = None) -> bool: ...
    def generate(self, prompt: str, system: str | None = None, json_mode: bool = False) -> str: ...
    def generate_json(self, prompt: str, system: str | None = None) -> dict[str, Any]: ...


class HostedOpenAICompatibleProvider:
    """Configurable OpenAI-compatible provider for production deployments (never used in zero-cost local dev)."""

    def __init__(self, base_url: str, api_key: str, model: str, timeout_sec: int = 120) -> None:
        if not base_url or not api_key:
            raise ValueError("Hosted provider requires both base_url and api_key.")
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout_sec = timeout_sec

    def is_running(self) -> bool:
        return bool(self.base_url and self.api_key)

    def is_model_available(self, model_name: str | None = None) -> bool:
        return self.is_running()

    def generate(self, prompt: str, system: str | None = None, json_mode: bool = False) -> str:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        payload: dict[str, Any] = {"model": self.model, "messages": messages, "temperature": 0.2}
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        resp = requests.post(
            f"{self.base_url}/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
            json=payload,
            timeout=self.timeout_sec,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"].strip()

    def generate_json(self, prompt: str, system: str | None = None) -> dict[str, Any]:
        raw = self.generate(prompt=prompt, system=system, json_mode=True)
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            m = re.search(r"\{.*\}", raw, flags=re.DOTALL)
            if m:
                return json.loads(m.group(0))
            raise ValueError("Hosted provider returned invalid JSON")


def build_llm_provider(
    llm_config: LLMConfig,
    provider_type: str = "ollama",
    hosted_base_url: str = "",
    hosted_api_key: str = "",
    hosted_model: str = "",
) -> LLMProvider:
    """Factory returning local Ollama by default, or hosted provider when explicitly configured."""
    if provider_type == "hosted":
        return HostedOpenAICompatibleProvider(
            base_url=hosted_base_url,
            api_key=hosted_api_key,
            model=hosted_model or llm_config.model,
            timeout_sec=llm_config.timeout_sec,
        )
    return OllamaClient(llm_config)
