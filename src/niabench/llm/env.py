"""Minimal .env loading (KEY=VALUE lines), so API keys never live in code."""

from __future__ import annotations

import os
from pathlib import Path


def find_dotenv(start: Path | None = None) -> Path | None:
    """The nearest .env file in `start` (default: cwd) or one of its parents."""
    here = (start or Path.cwd()).resolve()
    for folder in (here, *here.parents):
        candidate = folder / ".env"
        if candidate.is_file():
            return candidate
    return None


def parse_dotenv(text: str) -> dict[str, str]:
    values = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.removeprefix("export ").strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        values[key] = value
    return values


def load_dotenv(path: Path | None = None) -> None:
    """Load variables from .env into os.environ without overriding ones already set."""
    path = path or find_dotenv()
    if path is None:
        return
    for key, value in parse_dotenv(path.read_text()).items():
        os.environ.setdefault(key, value)


def require_env(name: str) -> str:
    """Return an environment variable (loading .env first), or raise a clear error."""
    load_dotenv()
    value = os.environ.get(name)
    if not value:
        from .base import LLMError

        raise LLMError(f"{name} is not set; add it to .env at the repo root or export it")
    return value
