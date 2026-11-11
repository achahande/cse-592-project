"""DeepSeek API (OpenAI-compatible). The key is read from DEEPSEEK_API_KEY (.env or environment).

Models (per api-docs.deepseek.com, Nov 2026): "deepseek-flash" (fast, cheap) and "deepseek-v4-pro".
"""

from __future__ import annotations

from typing import Any

from .base import LLMResponse, Message, as_messages
from .env import require_env
from .openai_compat import OpenAICompatibleClient

BASE_URL = "https://api.deepseek.com"
API_KEY_ENV = "DEEPSEEK_API_KEY"
DEFAULT_MODEL = "deepseek-flash"
MODELS = ("deepseek-flash", "deepseek-v4-pro")


def deepseek_client(model: str = DEFAULT_MODEL, **client_options: Any) -> OpenAICompatibleClient:
    """A reusable DeepSeek client (use this for many calls)."""
    return OpenAICompatibleClient(BASE_URL, require_env(API_KEY_ENV), model, **client_options)


def call_deepseek(
    prompt: str | list[Message],
    *,
    model: str = DEFAULT_MODEL,
    system: str | None = None,
    temperature: float | None = None,
    max_tokens: int | None = None,
    extra: dict[str, Any] | None = None,
) -> LLMResponse:
    """Send one prompt (or message list) to DeepSeek and return the response.

    Example:
        >>> call_deepseek("Find integers x, y with x*y = 377 and x < y.").text
    """
    client = deepseek_client(model)
    return client.complete(as_messages(prompt, system), temperature=temperature,
                           max_tokens=max_tokens, extra=extra)
