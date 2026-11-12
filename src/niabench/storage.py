"""On-disk layout: one folder per benchmark, named by a zero-padded id and an optional tag.

    <root>/<id>[-<tag>]/formula.smt2   the benchmark
    <root>/<id>[-<tag>]/formula.txt    readable infix version (for people and LLM prompts)
    <root>/<id>[-<tag>]/meta.json      hyperparameters, planted model and solver verdicts

Z3-unsolved benchmarks are tagged "unknown" (e.g. 000002-unknown), so
`ls <root>/*-unknown` lists them.
"""

from __future__ import annotations

import json
from pathlib import Path

FORMULA_FILE = "formula.smt2"
META_FILE = "meta.json"
READABLE_FILE = "formula.txt"
ID_WIDTH = 6
UNKNOWN_TAG = "unknown"


def format_id(bench_id: int) -> str:
    return f"{bench_id:0{ID_WIDTH}d}"


def folder_name(bench_id: int, tag: str | None = None) -> str:
    return format_id(bench_id) + (f"-{tag}" if tag else "")


def parse_id(name: str) -> int | None:
    """The numeric id of a benchmark folder name, or None if it is not one."""
    prefix = name.split("-", 1)[0]
    return int(prefix) if prefix.isdigit() else None


def next_id(root: Path) -> int:
    """One past the largest existing benchmark id in root (1 if none)."""
    if not root.exists():
        return 1
    ids = [i for p in root.iterdir() if p.is_dir() and (i := parse_id(p.name)) is not None]
    return max(ids, default=0) + 1


def write_benchmark(root: Path, bench_id: int, smt2: str, readable: str | None, meta: dict,
                    tag: str | None = None) -> Path:
    """Write a benchmark folder. `readable` may be None when no readable form exists."""
    folder = root / folder_name(bench_id, tag)
    folder.mkdir(parents=True, exist_ok=False)
    (folder / FORMULA_FILE).write_text(smt2, encoding="utf-8")
    if readable is not None:
        (folder / READABLE_FILE).write_text(readable, encoding="utf-8")
    (folder / META_FILE).write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return folder


def read_benchmark(folder: Path) -> tuple[str, dict]:
    return (folder / FORMULA_FILE).read_text(encoding="utf-8"), json.loads((folder / META_FILE).read_text(encoding="utf-8"))
