#!/usr/bin/env python
"""Import SMT-LIB instances into benchmarks/smtcomp/<subset>/ (see niabench.smtcomp_import.SUBSETS).

Reads the selection from benchmarks/smtcomp/index.csv (built by index_smtcomp.py),
the instance files from the SMT-LIB release archive and their competition runs
from the cached SMT-COMP result files.

Example:
    python scripts/import_smtcomp.py --archive ../data/QF_NIA.tar.zst --subset math-open --dry-run
    python scripts/import_smtcomp.py --archive ../data/QF_NIA.tar.zst --subset real-ultimate real-verymax
"""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

from niabench.screen import SCREEN_FILE, read_screen
from niabench.smtcomp import load_sources, read_index
from niabench.smtcomp_import import SUBSETS, import_subset, select

REPO_ROOT = Path(__file__).resolve().parent.parent


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--archive", type=Path, required=True, help="SMT-LIB release archive, e.g. QF_NIA.tar.zst")
    p.add_argument("--subset", nargs="+", choices=sorted(SUBSETS), required=True)
    p.add_argument("--seed", type=int, default=0, help="seed for sampled subsets")
    p.add_argument("--logic", default="QF_NIA")
    p.add_argument("--years", type=int, nargs="+", default=[2022, 2023, 2024, 2025, 2026])
    p.add_argument("--library-year", type=int, default=2026)
    p.add_argument("--cache", type=Path, default=REPO_ROOT / "data" / "smtcomp")
    p.add_argument("--index", type=Path, default=REPO_ROOT / "benchmarks" / "smtcomp" / "index.csv")
    p.add_argument("--out", type=Path, default=REPO_ROOT / "benchmarks" / "smtcomp")
    p.add_argument("--screen", type=Path, default=REPO_ROOT / "benchmarks" / "smtcomp" / SCREEN_FILE,
                   help="Z3 screen results, for subsets drawn from them")
    p.add_argument("--dry-run", action="store_true", help="only show what would be imported")
    return p.parse_args()


def main() -> None:
    args = parse_args()
    rows = read_index(args.index)
    screen = read_screen(args.screen) or None
    if args.dry_run:
        for name in args.subset:
            chosen = select(rows, SUBSETS[name], args.seed, screen)
            kinds = Counter(r.path.rsplit("/", 1)[-1].split("_")[0] for r in chosen)
            print(f"{name}: {len(chosen)} instances ({', '.join(f'{k} {n}' for k, n in kinds.most_common())})")
        return

    _, attempts = load_sources(args.cache, args.years, args.library_year, args.logic)
    for name in args.subset:
        folders = import_subset(args.archive, args.logic, rows, attempts, SUBSETS[name], args.out, args.seed, screen)
        readable = sum((f / "formula.txt").is_file() for f in folders)
        print(f"{name}: wrote {len(folders)} benchmarks ({readable} with formula.txt) → {args.out / name}")


if __name__ == "__main__":
    main()
