#!/usr/bin/env python
"""Check an answer against a benchmark: does it satisfy every constraint?

Values use the variable names shown in the benchmark's formula.txt, either as
arguments (x1=5 x2=-3) or read from a text file with one `name = value` line per
variable, such as an LLM reply (--from-file).

Examples:
    python scripts/check_answer.py benchmarks/smtcomp/math-solved-cubes/000001 x=1 y=1 z=2
    python scripts/check_answer.py benchmarks/synth/unbounded/000002-unknown --from-file reply.txt
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from niabench.answers import failed_constraints, parse_answer
from niabench.storage import FORMULA_FILE


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("benchmark", type=Path, help="benchmark folder")
    p.add_argument("values", nargs="*", help="name=value pairs")
    p.add_argument("--from-file", type=Path, help="read `name = value` lines from this file")
    args = p.parse_args()

    text = args.from_file.read_text(encoding="utf-8") if args.from_file else "\n".join(args.values)
    values = parse_answer(text)
    try:
        failed = failed_constraints((args.benchmark / FORMULA_FILE).read_text(encoding="utf-8"), values)
    except ValueError as exc:
        print(f"invalid answer: {exc}")
        return 2
    if failed:
        print(f"NOT solved: violates constraint(s) {', '.join(map(str, failed))}")
        return 1
    print("solved: satisfies every constraint")
    return 0


if __name__ == "__main__":
    sys.exit(main())
