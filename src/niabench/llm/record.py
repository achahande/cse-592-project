"""Saving an LLM call to disk, so every run can be audited later.

    <dir>/reply.txt       the final answer (what check_answer.py reads)
    <dir>/reasoning.txt   the model's reasoning trace, if the provider returned one
    <dir>/run.json        the exact request (messages, model, settings, prompt hash) and full response
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .base import LLMResponse, Message

REPLY_FILE = "reply.txt"
REASONING_FILE = "reasoning.txt"
RUN_FILE = "run.json"


def save_run(folder: Path, messages: list[Message], response: LLMResponse, **request: Any) -> Path:
    """Write one call's reply, reasoning and full record into folder (created if needed).

    Extra keyword arguments (provider, prompt name, sha256, benchmark, temperature, ...)
    are stored under "request" in run.json.
    """
    folder.mkdir(parents=True, exist_ok=True)
    (folder / REPLY_FILE).write_text(response.text, encoding="utf-8")
    if response.reasoning:
        (folder / REASONING_FILE).write_text(response.reasoning, encoding="utf-8")
    record = {
        "saved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "request": {**{k: (str(v) if isinstance(v, Path) else v) for k, v in request.items()}, "messages": messages},
        "response": response.to_dict(),
    }
    (folder / RUN_FILE).write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return folder
