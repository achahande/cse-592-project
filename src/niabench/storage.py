"""On-disk layout: one folder per benchmark, named by a zero-padded id.

    <root>/<id>/formula.smt2   the benchmark
    <root>/<id>/meta.json      hyperparameters, planted model and solver verdicts
"""

from __future__ import annotations

import json
from pathlib import Path

FORMULA_FILE = "formula.smt2"
META_FILE = "meta.json"
ID_WIDTH = 6


def format_id(bench_id: int) -> str:
    return f"{bench_id:0{ID_WIDTH}d}"


def next_id(root: Path) -> int:
    """One past the largest existing numeric benchmark id in root (1 if none)."""
    if not root.exists():
        return 1
    ids = [int(p.name) for p in root.iterdir() if p.is_dir() and p.name.isdigit()]
    return max(ids, default=0) + 1


def write_benchmark(root: Path, bench_id: int, smt2: str, meta: dict) -> Path:
    folder = root / format_id(bench_id)
    folder.mkdir(parents=True, exist_ok=False)
    (folder / FORMULA_FILE).write_text(smt2)
    (folder / META_FILE).write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")
    return folder


def read_benchmark(folder: Path) -> tuple[str, dict]:
    return (folder / FORMULA_FILE).read_text(), json.loads((folder / META_FILE).read_text())
