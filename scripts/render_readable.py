#!/usr/bin/env python
"""Write a readable formula.txt next to each benchmark's formula.smt2.

New benchmarks get formula.txt automatically; use this script for older ones
or after changing the renderer. The arithmetic is simplified for display
(constant folding, identities); the result is equivalent to formula.smt2.

Example:
    python scripts/render_readable.py                       # all of benchmarks/synth
    python scripts/render_readable.py benchmarks/synth/unbounded/000002-unknown
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from niabench.readable import render_clause, render_document
from niabench.simplify import simplify_formula
from niabench.smtlib import from_smtlib
from niabench.storage import FORMULA_FILE, META_FILE, READABLE_FILE, parse_id

REPO_ROOT = Path(__file__).resolve().parent.parent


def benchmark_folders(paths: list[Path]) -> list[Path]:
    """Every folder containing formula.smt2 at or below the given paths."""
    found = []
    for path in paths:
        if (path / FORMULA_FILE).is_file():
            found.append(path)
        else:
            found += sorted(p.parent for p in path.rglob(FORMULA_FILE))
    return found


def render_folder(folder: Path) -> None:
    formula = simplify_formula(from_smtlib((folder / FORMULA_FILE).read_text()))
    bench_id = parse_id(folder.name)
    title = f"Benchmark {folder.name.split('-')[0]}" if bench_id is not None else folder.name
    (folder / READABLE_FILE).write_text(render_document(formula, title=title))

    meta_path = folder / META_FILE
    if meta_path.is_file():
        meta = json.loads(meta_path.read_text())
        meta.setdefault("formula", {}).pop("infix", None)  # superseded field from older versions
        meta["formula"]["readable"] = [render_clause(c) for c in formula.clauses]
        meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("paths", nargs="*", type=Path, default=[REPO_ROOT / "benchmarks" / "synth"])
    folders = benchmark_folders(p.parse_args().paths)
    for folder in folders:
        render_folder(folder)
    print(f"wrote {READABLE_FILE} for {len(folders)} benchmarks")


if __name__ == "__main__":
    main()
