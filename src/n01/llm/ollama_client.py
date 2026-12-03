"""Local Ollama HTTP client with sequential execution, retries, and JSON validation."""

from __future__ import annotations

import json
import re
import threading
import time
from typing import Any

import requests

from n01.config import LLMConfig


class OllamaError(RuntimeError):
    """Raised when local Ollama inference fails."""


class OllamaClient:
    """Memory-conscious, sequential client for local Ollama inference."""

    _lock = threading.Lock()

    def __init__(self, config: LLMConfig) -> None:
        self.config = config
        self._session = requests.Session()

    def is_running(self) -> bool:
        try:
            resp = self._session.get(f"{self.config.base_url}/api/tags", timeout=5)
            return resp.status_code == 200
        except requests.RequestException:
            return False

    def list_models(self) -> list[str]:
        try:
            resp = self._session.get(f"{self.config.base_url}/api/tags", timeout=5)
            resp.raise_for_status()
            data = resp.json()
            return [m.get("name", "") for m in data.get("models", []) if m.get("name")]
        except requests.RequestException:
            return []

    def is_model_available(self, model_name: str | None = None) -> bool:
        target = model_name or self.config.model
        models = self.list_models()
        return any(m == target or m.startswith(f"{target}:") for m in models)

    def generate(self, prompt: str, system: str | None = None, json_mode: bool = False) -> str:
        """Execute a single sequential generation request against local Ollama."""
        payload: dict[str, Any] = {
            "model": self.config.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "num_ctx": self.config.num_ctx,
                "temperature": self.config.temperature,
                "num_predict": self.config.max_tokens,
            },
        }
        if system:
            payload["system"] = system
        if json_mode:
            payload["format"] = "json"

        last_err: Exception | None = None
        for attempt in range(self.config.max_retries + 1):
            try:
                with self._lock:
                    resp = self._session.post(
                        f"{self.config.base_url}/api/generate",
                        json=payload,
                        timeout=self.config.timeout_sec,
                    )
                resp.raise_for_status()
                body = resp.json()
                text = (body.get("response") or "").strip()
                if text:
                    return text
                last_err = OllamaError("Empty response from Ollama")
            except (requests.RequestException, ValueError) as exc:
                last_err = exc
            if attempt < self.config.max_retries:
                time.sleep(1.5 * (attempt + 1))

        raise OllamaError(f"Ollama generation failed after retries: {last_err}")

    def generate_json(self, prompt: str, system: str | None = None) -> dict[str, Any]:
        """Generate and parse a JSON object from Ollama."""
        raw = self.generate(prompt=prompt, system=system, json_mode=True)
        return self._extract_json(raw)

    @staticmethod
    def _extract_json(text: str) -> dict[str, Any]:
        try:
            parsed = json.loads(text)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass

        match = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if match:
            parsed = json.loads(match.group(0))
            if isinstance(parsed, dict):
                return parsed
        raise ValueError(f"Could not parse JSON object from Ollama response: {text[:200]}")
