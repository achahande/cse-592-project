#!/usr/bin/env python
"""Build benchmarks/smtcomp/index.csv: every SMT-LIB instance of a logic with its SMT-COMP history.

Needs the SMT-LIB release archive for the logic (e.g. QF_NIA.tar.zst from
https://zenodo.org/records/16740866), kept outside the repo. The SMT-COMP
result files are downloaded into --cache on first use.

Example:
    python scripts/index_smtcomp.py --archive ../data/QF_NIA.tar.zst
"""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

from niabench.smtcomp import TIERS, archive_sizes, build_index, load_sources, write_index

REPO_ROOT = Path(__file__).resolve().parent.parent


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--archive", type=Path, required=True, help="SMT-LIB release archive, e.g. QF_NIA.tar.zst")
    p.add_argument("--logic", default="QF_NIA")
    p.add_argument("--years", type=int, nargs="+", default=[2022, 2023, 2024, 2025, 2026],
                   help="competition years whose results are used")
    p.add_argument("--library-year", type=int, default=2026, help="year of the benchmark list giving :status")
    p.add_argument("--cache", type=Path, default=REPO_ROOT / "data" / "smtcomp",
                   help="where downloaded SMT-COMP files are kept (git-ignored)")
    p.add_argument("--out", type=Path, default=REPO_ROOT / "benchmarks" / "smtcomp" / "index.csv")
    return p.parse_args()


def main() -> None:
    args = parse_args()
    library, attempts = load_sources(args.cache, args.years, args.library_year, args.logic)
    sizes = archive_sizes(args.archive, args.logic)
    missing = sorted(set(library) - set(sizes))
    if missing:
        raise SystemExit(f"{len(missing)} library instances are not in {args.archive}, e.g. {missing[0]}")

    rows = build_index(library, attempts, sizes)
    write_index(rows, args.out)

    counts = Counter((r.tier, r.family) for r in rows)
    print(f"{len(rows)} {args.logic} instances, results from {', '.join(map(str, args.years))} → {args.out}")
    for tier in TIERS:
        total = sum(n for (t, _), n in counts.items() if t == tier)
        families = ", ".join(f"{f} {n}" for (t, f), n in counts.most_common() if t == tier)
        print(f"  {tier:17s} {total:6d}   {families}")


if __name__ == "__main__":
    main()
