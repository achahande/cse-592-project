#!/usr/bin/env python
"""Re-run Z3 on existing benchmarks and update their verdicts and -unknown tags.

By default, re-checks only benchmarks with a crashed ("error") run. Uses each
benchmark's original timeout, seeds and strategies.

Examples:
    python scripts/recheck_z3.py                          # errored runs under benchmarks/synth
    python scripts/recheck_z3.py --all benchmarks/synth/unbounded
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from niabench.pipeline import recheck
from niabench.storage import FORMULA_FILE, META_FILE

REPO_ROOT = Path(__file__).resolve().parent.parent


def has_error_run(folder: Path) -> bool:
    meta = json.loads((folder / META_FILE).read_text())
    return any(r["result"] == "error" for r in meta["z3"]["runs"])


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("paths", nargs="*", type=Path, default=[REPO_ROOT / "benchmarks" / "synth"])
    p.add_argument("--all", action="store_true", help="re-check every benchmark, not only errored ones")
    args = p.parse_args()

    folders = sorted({f.parent for path in args.paths for f in path.rglob(FORMULA_FILE)})
    if not args.all:
        folders = [f for f in folders if has_error_run(f)]
    for folder in folders:
        old, new, target = recheck(folder)
        print(f"{folder.relative_to(REPO_ROOT) if folder.is_relative_to(REPO_ROOT) else folder}: {old} -> {new}"
              + (f"  (renamed to {target.name})" if target != folder else ""))
    print(f"re-checked {len(folders)} benchmarks")


if __name__ == "__main__":
    main()
