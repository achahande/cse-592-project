#!/usr/bin/env python
"""Screen a pool of SMT-LIB instances with one quick Z3 run each (see niabench.screen).

Selects instances from benchmarks/smtcomp/index.csv by tier, family and size,
reads them from the release archive and runs Z3 once on each (default
strategy, seed 0), --workers at a time. Results go to
benchmarks/smtcomp/screen-z3.csv; re-running skips instances already screened.
Subsets with `screened` set (e.g. real-verymax) are then drawn from the result.

Keep --workers well below the number of logical processors: each run needs a
core to itself, or it times out more often and the screen reports unknown
for instances Z3 would solve.

Example:
    python scripts/screen_z3.py --archive ../data/QF_NIA.tar.zst --workers 12
"""

from __future__ import annotations

import argparse
import os
import time
from collections import Counter
from pathlib import Path

from niabench.screen import SCREEN_FILE, screen_instances
from niabench.smtcomp import SOLVED_SAT, read_index
from niabench.smtcomp_import import VERYMAX, Subset, read_instances, select

REPO_ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--archive", type=Path, required=True, help="SMT-LIB release archive, e.g. QF_NIA.tar.zst")
    p.add_argument("--logic", default="QF_NIA")
    p.add_argument("--tier", default=SOLVED_SAT)
    p.add_argument("--family", default=VERYMAX)
    p.add_argument("--max-bytes", type=int, default=20_000)
    p.add_argument("--timeout", type=float, default=10.0, help="Z3 timeout per run, seconds")
    p.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    p.add_argument("--index", type=Path, default=REPO_ROOT / "benchmarks" / "smtcomp" / "index.csv")
    p.add_argument("--out", type=Path, default=REPO_ROOT / "benchmarks" / "smtcomp" / SCREEN_FILE)
    args = p.parse_args()

    pool = Subset("screen", "screen pool", tiers=(args.tier,), families=(args.family,), max_bytes=args.max_bytes)
    paths = [r.path for r in select(read_index(args.index), pool)]
    print(f"screening {len(paths)} instances ({args.family}, {args.tier}, <= {args.max_bytes} bytes) "
          f"with {args.workers} workers, {args.timeout:g} s each")
    start = time.monotonic()
    results = screen_instances(read_instances(args.archive, args.logic, paths), args.out,
                               timeout_s=args.timeout, workers=args.workers)
    counts = Counter(results[p] for p in paths if p in results)
    print(f"done in {time.monotonic() - start:.0f}s: {dict(counts)} → {args.out}")


if __name__ == "__main__":
    main()
