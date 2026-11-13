#!/usr/bin/env python
"""Write disguised copies of benchmarks (see niabench.disguise).

Each benchmark folder in SOURCE gets a copy with the same id in --out, over new
variables x1..xn after a random invertible integer change of variables, with all
terms expanded. The change of variables is stored in meta.json. Copies have no
Z3 results; run recheck_z3.py on --out afterwards.

Expanding the terms can make large formulas much larger; --max-vars skips them.

Example:
    python scripts/disguise_benchmarks.py benchmarks/smtcomp/math-unsolved --max-vars 30
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from niabench.disguise import disguise_folder
from niabench.storage import FORMULA_FILE, META_FILE, next_id


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("source", type=Path, help="folder of benchmark folders, e.g. benchmarks/smtcomp/math-unsolved")
    p.add_argument("--out", type=Path, help="output folder (default: <source>-disguised)")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--max-vars", type=int, help="skip benchmarks with more variables than this")
    args = p.parse_args()

    out = args.out or args.source.with_name(args.source.name + "-disguised")
    if next_id(out) != 1:
        raise SystemExit(f"{out} already has benchmarks; delete it to regenerate")
    folders = sorted(f.parent for f in args.source.glob(f"*/{FORMULA_FILE}"))
    if args.max_vars is not None:
        folders = [f for f in folders if num_vars(f) <= args.max_vars]
    for folder in folders:
        disguise_folder(folder, out, args.seed)
    print(f"wrote {len(folders)} disguised benchmarks → {out}")


def num_vars(folder: Path) -> int:
    return json.loads((folder / META_FILE).read_text(encoding="utf-8"))["formula"]["num_vars"]


if __name__ == "__main__":
    main()
