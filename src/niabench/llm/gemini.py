"""Google Gemini via its OpenAI-compatible endpoint. The key is read from GEMINI_API_KEY.

Docs: https://aistudio.google.com/docs/openai. Thinking can be tuned with
extra={"reasoning_effort": "minimal" | "low" | "medium" | "high"}.
"""

from __future__ import annotations

from typing import Any

from .base import LLMResponse, Message, as_messages
from .env import require_env
from .openai_compat import OpenAICompatibleClient

BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai"
API_KEY_ENV = "GEMINI_API_KEY"
# As of Nov 2026 on the free tier: gemini-3.5-flash works; gemini-3.8-flash often returns 503
# (high demand); Pro models have a quota of 0 (HTTP 429) unless billing is enabled.
DEFAULT_MODEL = "gemini-3.5-flash"
MODELS = ("gemini-3.5-flash", "gemini-3.8-flash", "gemini-pro-latest")  # all: gemini_client().list_models()


def gemini_client(model: str = DEFAULT_MODEL, **client_options: Any) -> OpenAICompatibleClient:
    """A reusable Gemini client (use this for many calls)."""
    return OpenAICompatibleClient(BASE_URL, require_env(API_KEY_ENV), model, **client_options)


def call_gemini(
    prompt: str | list[Message],
    *,
    model: str = DEFAULT_MODEL,
    system: str | None = None,
    temperature: float | None = None,
    max_tokens: int | None = None,
    extra: dict[str, Any] | None = None,
) -> LLMResponse:
    """Send one prompt (or message list) to Gemini and return the response."""
    client = gemini_client(model)
    return client.complete(as_messages(prompt, system), temperature=temperature,
                           max_tokens=max_tokens, extra=extra)
