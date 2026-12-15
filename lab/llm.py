"""DeepSeek OpenAI-compatible client and .env loader."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]


@dataclass
class LLMResponse:
    content: str
    prompt_tokens: int = 0
    completion_tokens: int = 0

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


def load_env(env_path: str | Path | None = None, *, override: bool = False) -> dict[str, str]:
    """Load KEY=VALUE lines from the project .env into os.environ."""
    path = Path(env_path) if env_path is not None else PROJECT_ROOT / ".env"
    values: dict[str, str] = {}
    if not path.exists():
        return values

    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        if not key:
            continue
        values[key] = value
        if override or key not in os.environ:
            os.environ[key] = value
    return values


class LLM:
    """Thin wrapper around the OpenAI-compatible DeepSeek chat endpoint."""

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.deepseek.com",
        model: str = "deepseek-chat",
        temperature: float = 0.0,
        timeout: float = 120.0,
    ) -> None:
        if not api_key:
            raise ValueError("API key is required")
        self._api_key = api_key
        self.base_url = base_url
        self.model = model
        self.temperature = temperature
        self.timeout = timeout

        from openai import OpenAI

        self._client = OpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=timeout,
        )

    @classmethod
    def from_env(cls, env_path: str | Path | None = None) -> "LLM":
        load_env(env_path)
        api_key = os.environ.get("DEEPSEEK_API_KEY", "").strip()
        if not api_key or api_key == "sk-xxxxxxxx":
            raise RuntimeError(
                "DEEPSEEK_API_KEY is not set. Put it in the project root .env file."
            )
        base_url = (
            os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com").strip()
            or "https://api.deepseek.com"
        )
        model = os.environ.get("MODEL", "deepseek-chat").strip() or "deepseek-chat"
        return cls(api_key=api_key, base_url=base_url, model=model)

    def chat(self, messages: list[dict[str, str]]) -> LLMResponse:
        response = self._client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=self.temperature,
        )
        if not response.choices:
            return LLMResponse(content="")
        choice = response.choices[0]
        content = getattr(choice.message, "content", None) or ""
        usage = getattr(response, "usage", None)
        return LLMResponse(
            content=content,
            prompt_tokens=int(getattr(usage, "prompt_tokens", 0) or 0),
            completion_tokens=int(getattr(usage, "completion_tokens", 0) or 0),
        )
