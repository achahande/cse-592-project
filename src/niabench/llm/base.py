"""Provider-independent types for chat LLM calls."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, TypedDict


class Message(TypedDict):
    role: str  # "system" | "user" | "assistant"
    content: str


class LLMError(RuntimeError):
    """A failed LLM call: missing key, HTTP error after retries, or a malformed response."""


@dataclass
class LLMResponse:
    text: str
    model: str
    latency_s: float
    reasoning: str | None = None  # reasoning trace, if the model returns one
    finish_reason: str | None = None
    usage: dict[str, Any] = field(default_factory=dict)  # token counts as reported by the provider

    def to_dict(self) -> dict:
        return asdict(self)


def as_messages(prompt: str | list[Message], system: str | None = None) -> list[Message]:
    """Accept a plain prompt or a message list; optionally prepend a system message."""
    messages: list[Message] = [{"role": "user", "content": prompt}] if isinstance(prompt, str) else list(prompt)
    if system is not None:
        messages.insert(0, {"role": "system", "content": system})
    return messages
