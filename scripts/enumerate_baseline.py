#!/usr/bin/env python
"""Run the brute-force baseline (niabench.fast_enumeration) on benchmarks.

Searches every point with |x_i| <= --bound, growing the box by doubling, and
stores the result in each meta.json as `enumeration_baseline`: the bound
reached, points checked, whether the box was finished, the solution found
and the time taken. Benchmarks that already have a result are skipped unless
--force is given.

Example:
    python scripts/enumerate_baseline.py benchmarks/smtcomp/math-solved-cubes --bound 1000
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from niabench.fast_enumeration import baseline_folder
from niabench.storage import FORMULA_FILE, META_FILE


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("paths", nargs="+", type=Path)
    p.add_argument("--bound", type=int, required=True, help="search |x_i| <= this")
    p.add_argument("--max-points", type=int, help="give up after this many points (default: no limit)")
    p.add_argument("--force", action="store_true", help="re-run benchmarks that already have a result")
    args = p.parse_args()

    folders = sorted({f.parent for path in args.paths for f in path.rglob(FORMULA_FILE)})
    if not args.force:
        folders = [f for f in folders
                   if "enumeration_baseline" not in json.loads((f / META_FILE).read_text(encoding="utf-8"))]
    outcomes: Counter = Counter()
    for i, folder in enumerate(folders, start=1):
        r = baseline_folder(folder, args.bound, args.max_points)
        if "error" in r:
            kind, outcome = "error", f"error: {r['error']}"
        elif r["solution"] is not None:
            kind, outcome = "found", f"found {r['solution']} (bound {r['bound']})"
        elif r["complete"]:
            kind, outcome = "none in box", "no solution in the box"
        elif r["max_points"] is not None and r["points_checked"] >= r["max_points"]:
            kind, outcome = "point limit", f"no solution up to bound {r['bound']} (point limit)"
        else:
            kind, outcome = "too many variables", f"no solution up to bound {r['bound']} (too many variables to go further)"
        outcomes[kind] += 1
        print(f"[{i}/{len(folders)}] {folder}: {outcome}, {r.get('time_s', 0):.1f}s", flush=True)
    print(f"done: {dict(outcomes)}")


if __name__ == "__main__":
    main()
