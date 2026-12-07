#!/usr/bin/env python
"""Give an SMT solver (Z3 or cvc5) a time budget comparable to an LLM's, on benchmarks Z3 left unknown at 10 s.

Two experiments, run in sequence on each benchmark:
  long      a few long runs (default: both strategies, seed 0, 300 s, 2 at a time)
  restarts  many short runs (default: both strategies, seeds 0-14, 10 s, 4 at a time)

Results go into meta.json as "<solver>_long" and "<solver>_restarts" (e.g. "z3_long",
"cvc5_restarts"). With --solver cvc5 there is one strategy, so the run counts are kept
equal to Z3's by using seeds: long = seeds 0-1 x 300 s, restarts = seeds 0-29 x 10 s.
The original 10 s verdict
("z3_verdict", "z3") and the folder's -unknown tag are left unchanged.

--calibrate checks that running k copies at once does not slow each copy down: it runs
one fixed (formula, strategy, seed) alone and then as k identical copies, and compares
the solve times. Keep the machine otherwise idle (and plugged in) while measuring.

Examples:
    python scripts/z3_budget.py --calibrate benchmarks/synth/unbounded/n4_m4/000017:qfnia:1
    python scripts/z3_budget.py benchmarks/synth/bounded/n3/000069-unknown
    python scripts/z3_budget.py --solver cvc5 --long-parallel 2 --restart-parallel 2 <folders>
"""

from __future__ import annotations

import argparse
import json
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path

from niabench.solver import CVC5, STRATEGIES, SolverConfig, run_z3, solver_version, verdict
from niabench.storage import META_FILE, read_benchmark


def experiment(smt2: str, cfg: SolverConfig, max_parallel: int) -> dict:
    start = time.monotonic()
    results = run_z3(smt2, cfg, max_parallel=max_parallel)
    wall = time.monotonic() - start
    decided = [r.time_s for r in results if r.result in ("sat", "unsat")]
    return {
        "solver": "cvc5" if cfg.strategies == (CVC5,) else "z3",
        "version": solver_version(cfg.strategies[0]),
        "date": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "timeout_s": cfg.timeout_s,
        "seeds": list(cfg.seeds),
        "strategies": list(cfg.strategies),
        "max_parallel": max_parallel,
        "budget_s": cfg.timeout_s * len(results),
        "wall_s": round(wall, 1),
        "verdict": verdict(results),
        "first_solve_s": min(decided) if decided else None,
        "runs": [r.to_dict() for r in results],
    }


def summarize(name: str, rec: dict) -> str:
    outcome = {}
    for r in rec["runs"]:
        outcome[r["result"]] = outcome.get(r["result"], 0) + 1
    first = f", fastest solve {rec['first_solve_s']:.1f} s" if rec["first_solve_s"] is not None else ""
    return (f"  {name}: {len(rec['runs'])} runs x {rec['timeout_s']:g} s = {rec['budget_s']:g} s budget, "
            f"{rec['max_parallel']} at a time, wall {rec['wall_s']} s -> {rec['verdict']} {outcome}{first}")


def calibrate(spec: str, widths: list[int]) -> None:
    folder, strategy, seed = spec.rsplit(":", 2)
    smt2, _ = read_benchmark(Path(folder))
    print(f"calibration: {folder} [{strategy}, seed {seed}]")
    solo = None
    for k in widths:
        cfg = SolverConfig(timeout_s=120, seeds=(int(seed),) * k, strategies=(strategy,))
        results = run_z3(smt2, cfg, max_parallel=k)
        times = [r.time_s for r in results if r.result in ("sat", "unsat")]
        if len(times) != k:
            print(f"  {k} at once: not all copies decided: {[r.result for r in results]}")
            continue
        mean = statistics.mean(times)
        solo = solo or mean
        print(f"  {k} at once: mean {mean:.2f} s (min {min(times):.2f}, max {max(times):.2f}) "
              f"-> {mean / solo:.2f}x solo")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("benchmarks", nargs="*", type=Path)
    p.add_argument("--solver", choices=["z3", "cvc5"], default="z3")
    p.add_argument("--calibrate", nargs="+", metavar="FOLDER:STRATEGY:SEED",
                   help="measure parallel slowdown on these fixed runs instead of running experiments")
    p.add_argument("--widths", type=int, nargs="+", default=[1, 2, 4], help="copies at once for --calibrate")
    p.add_argument("--long-timeout", type=float, default=300.0)
    p.add_argument("--long-seeds", type=int, nargs="+", default=[0])
    p.add_argument("--long-parallel", type=int, default=2)
    p.add_argument("--restart-timeout", type=float, default=10.0)
    p.add_argument("--restart-seeds", type=int, default=15, help="seeds 0..N-1 per strategy")
    p.add_argument("--restart-parallel", type=int, default=4)
    p.add_argument("--dry-run", action="store_true", help="print results without writing meta.json")
    args = p.parse_args()

    if args.calibrate:
        for spec in args.calibrate:
            calibrate(spec, args.widths)
        return
    if not args.benchmarks:
        p.error("give benchmark folders or --calibrate")

    if args.solver == "z3":
        strategies, long_seeds, restart_seeds = STRATEGIES, tuple(args.long_seeds), tuple(range(args.restart_seeds))
    else:  # one strategy: double the seeds so the run counts match Z3's two strategies
        n_long = 2 * len(args.long_seeds)
        strategies, long_seeds, restart_seeds = (CVC5,), tuple(range(n_long)), tuple(range(2 * args.restart_seeds))
    experiments = {
        f"{args.solver}_long": (SolverConfig(timeout_s=args.long_timeout, seeds=long_seeds, strategies=strategies),
                                args.long_parallel),
        f"{args.solver}_restarts": (SolverConfig(timeout_s=args.restart_timeout, seeds=restart_seeds,
                                                 strategies=strategies),
                                    args.restart_parallel),
    }
    for folder in args.benchmarks:
        smt2, meta = read_benchmark(folder)
        print(f"{folder} (10 s verdict: {meta.get('z3_verdict')})", flush=True)
        for key, (cfg, width) in experiments.items():
            meta[key] = experiment(smt2, cfg, width)
            print(summarize(key, meta[key]), flush=True)
            if not args.dry_run:
                (folder / META_FILE).write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n",
                                                encoding="utf-8")


if __name__ == "__main__":
    main()
