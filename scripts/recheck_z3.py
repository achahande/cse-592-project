#!/usr/bin/env python
"""Run Z3 on existing benchmarks and update their verdicts and -unknown tags.

By default, checks only benchmarks with a crashed ("error") run and benchmarks
never checked with Z3 (e.g. imported SMT-LIB instances). Previously checked
benchmarks keep their original timeout, seeds and strategies unless any of
--timeout, --seeds or --strategies is given; never-checked ones use these
options or, if absent, the same defaults as generation (10 s, seeds 0-2, both strategies).

Each benchmark runs every seed x strategy combination at once, so make sure the
machine has at least that many cores free, or Z3 runs slower and times out more.

Examples:
    python scripts/recheck_z3.py                          # errored runs under benchmarks/synth
    python scripts/recheck_z3.py --all benchmarks/synth/unbounded
    python scripts/recheck_z3.py benchmarks/smtcomp       # never-checked imported instances
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from niabench.pipeline import recheck
from niabench.solver import STRATEGIES, SolverConfig
from niabench.storage import FORMULA_FILE, META_FILE

REPO_ROOT = Path(__file__).resolve().parent.parent


def needs_check(folder: Path) -> bool:
    meta = json.loads((folder / META_FILE).read_text(encoding="utf-8"))
    return "z3" not in meta or any(r["result"] == "error" for r in meta["z3"]["runs"])


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("paths", nargs="*", type=Path, default=[REPO_ROOT / "benchmarks" / "synth"])
    p.add_argument("--all", action="store_true", help="re-check every benchmark, not only errored or unchecked ones")
    p.add_argument("--timeout", type=float, help="Z3 timeout per run, seconds")
    p.add_argument("--seeds", type=int, nargs="+")
    p.add_argument("--strategies", nargs="+", choices=STRATEGIES)
    args = p.parse_args()

    defaults = SolverConfig()
    override = None
    if args.timeout is not None or args.seeds or args.strategies:
        override = SolverConfig(timeout_s=args.timeout or defaults.timeout_s,
                                seeds=tuple(args.seeds or defaults.seeds),
                                strategies=tuple(args.strategies or defaults.strategies))

    folders = sorted({f.parent for path in args.paths for f in path.rglob(FORMULA_FILE)})
    if not args.all:
        folders = [f for f in folders if needs_check(f)]
    start = time.monotonic()
    for i, folder in enumerate(folders, start=1):
        never_checked = "z3" not in json.loads((folder / META_FILE).read_text(encoding="utf-8"))
        old, new, target = recheck(folder, override or (defaults if never_checked else None))
        name = folder.relative_to(REPO_ROOT) if folder.is_relative_to(REPO_ROOT) else folder
        print(f"[{i}/{len(folders)}, {time.monotonic() - start:.0f}s] {name}: {old or 'unchecked'} -> {new}"
              + (f"  (renamed to {target.name})" if target != folder else ""), flush=True)
    print(f"checked {len(folders)} benchmarks")


if __name__ == "__main__":
    main()
