"""Client for OpenAI-compatible /chat/completions endpoints (DeepSeek and others).

Uses only the standard library. Retries on rate limits, server errors and
network failures with exponential backoff.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

from .base import LLMError, LLMResponse, Message

RETRYABLE_STATUS = {408, 429, 500, 502, 503, 504}


@dataclass
class OpenAICompatibleClient:
    base_url: str
    api_key: str
    model: str
    timeout_s: float = 300.0
    max_retries: int = 4
    backoff_s: float = 2.0

    def complete(
        self,
        messages: list[Message],
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
        extra: dict[str, Any] | None = None,
    ) -> LLMResponse:
        """Send one chat completion request. `extra` is merged into the request body as-is."""
        payload: dict[str, Any] = {"model": self.model, "messages": messages, "stream": False}
        if temperature is not None:
            payload["temperature"] = temperature
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        payload.update(extra or {})

        start = time.perf_counter()
        body = self._post_with_retries(payload)
        return self._parse(body, time.perf_counter() - start)

    def list_models(self) -> list[str]:
        """Model ids available to this key (GET /models)."""
        request = urllib.request.Request(
            f"{self.base_url.rstrip('/')}/models",
            headers={"Authorization": f"Bearer {self.api_key}"},
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_s) as response:
                body = json.loads(response.read())
        except urllib.error.HTTPError as exc:
            raise LLMError(f"HTTP {exc.code} from {self.base_url}: {exc.read().decode(errors='replace')[:500]}") from exc
        return sorted(m["id"] for m in body.get("data", []))

    def _post_with_retries(self, payload: dict) -> dict:
        for attempt in range(self.max_retries + 1):
            try:
                return self._post(payload)
            except urllib.error.HTTPError as exc:
                detail = exc.read().decode(errors="replace")[:500]
                if exc.code not in RETRYABLE_STATUS or attempt == self.max_retries:
                    raise LLMError(f"HTTP {exc.code} from {self.base_url}: {detail}") from exc
            except (urllib.error.URLError, TimeoutError) as exc:
                if attempt == self.max_retries:
                    raise LLMError(f"request to {self.base_url} failed: {exc}") from exc
            time.sleep(self.backoff_s * 2**attempt)
        raise AssertionError("unreachable")

    def _post(self, payload: dict) -> dict:
        request = urllib.request.Request(
            f"{self.base_url.rstrip('/')}/chat/completions",
            data=json.dumps(payload).encode(),
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=self.timeout_s) as response:
            return json.loads(response.read())

    def _parse(self, body: dict, latency_s: float) -> LLMResponse:
        try:
            choice = body["choices"][0]
            message = choice["message"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError(f"malformed response: {str(body)[:500]}") from exc
        return LLMResponse(
            text=message.get("content") or "",
            model=body.get("model", self.model),
            latency_s=latency_s,
            reasoning=message.get("reasoning_content"),
            finish_reason=choice.get("finish_reason"),
            usage=body.get("usage") or {},
        )
