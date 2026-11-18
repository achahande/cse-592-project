#!/usr/bin/env python
"""Generate synthetic QF_NIA benchmarks with planted models.

Example:
    python scripts/generate_synth.py --preset bounded --count 50
    python scripts/generate_synth.py --preset unbounded --count 50 -n 4 -D 4 --timeout 30
"""

from __future__ import annotations

import argparse
from pathlib import Path

from niabench.config import PRESETS, preset
from niabench.pipeline import PipelineConfig, run
from niabench.solver import STRATEGIES, SolverConfig

REPO_ROOT = Path(__file__).resolve().parent.parent


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--preset", choices=sorted(PRESETS), default="bounded")
    p.add_argument("--count", type=int, default=10, help="number of benchmarks to keep")
    p.add_argument("--out", type=Path, help="output folder (default: benchmarks/synth/<preset>)")
    p.add_argument("--seed", type=int, default=0, help="master random seed")
    p.add_argument("--max-attempts", type=int, help="give up after this many candidates (default 100×count)")
    p.add_argument("--solved-fraction", type=float, default=0.0,
                   help="also keep this fraction of Z3-solved formulas (0 = unsolved only, 1 = all)")

    g = p.add_argument_group("generator knobs (override the preset)")
    g.add_argument("-n", "--num-vars", type=int)
    g.add_argument("-m", "--num-clauses", type=int)
    g.add_argument("-k", "--max-clause-width", type=int)
    g.add_argument("-d", "--max-depth", type=int)
    g.add_argument("-D", "--max-degree", type=int)
    g.add_argument("-E", "--magnitude-exp", type=float)
    g.add_argument("--value-bound", type=int)
    g.add_argument("--min-degree", type=int)
    g.add_argument("--eq-fraction", type=float)

    s = p.add_argument_group("solver filter")
    s.add_argument("--timeout", type=float, default=10.0, help="Z3 timeout per run, seconds")
    s.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    s.add_argument("--strategies", nargs="+", choices=STRATEGIES, default=list(STRATEGIES))

    e = p.add_argument_group("enumeration stratification")
    e.add_argument("--enum-bound", type=int, default=20, help="search |x_i| <= this bound")
    e.add_argument("--enum-max-points", type=int, default=200_000)
    return p.parse_args()


def main() -> None:
    args = parse_args()
    gen = preset(
        args.preset,
        num_vars=args.num_vars,
        num_clauses=args.num_clauses,
        max_clause_width=args.max_clause_width,
        max_depth=args.max_depth,
        max_degree=args.max_degree,
        magnitude_exp=args.magnitude_exp,
        value_bound=args.value_bound,
        min_degree=args.min_degree,
        eq_fraction=args.eq_fraction,
    )
    cfg = PipelineConfig(
        gen=gen,
        solver=SolverConfig(timeout_s=args.timeout, seeds=tuple(args.seeds), strategies=tuple(args.strategies)),
        enum_bound=args.enum_bound,
        enum_max_points=args.enum_max_points,
        solved_fraction=args.solved_fraction,
    )
    out = args.out or REPO_ROOT / "benchmarks" / "synth" / args.preset
    stats = run(out, args.count, cfg, seed=args.seed, max_attempts=args.max_attempts)
    print(f"\nkept {stats.kept}/{stats.attempts} candidates "
          f"({stats.kept_unsolved} Z3-unsolved, {stats.kept_solved} Z3-solved, {stats.kept_error} Z3-error; "
          f"duplicates {stats.duplicates}, verdicts {stats.by_verdict}) → {out}")


if __name__ == "__main__":
    main()
