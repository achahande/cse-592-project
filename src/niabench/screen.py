"""A quick Z3 screen over many instances: one run each, several at a time.

Used to narrow a large pool before the full check (every seed x strategy) on
the instances the screen leaves. A single configuration can be badly biased:
on VeryMax, the default strategy with seed 0 solved 1 of 45 instances that
other seeds and the qfnia tactic solved, so screen results are only a
pre-filter and the full check decides. Each run still goes through
solver.run_z3, so it has a hard deadline in its own process. Results are
appended to a CSV as they arrive, so an interrupted screen resumes where it
stopped.
"""

from __future__ import annotations

import csv
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Callable, Mapping

import z3

from .solver import RunResult, SolverConfig, run_z3

SCREEN_FILE = "screen-z3.csv"
FIELDS = ("path", "result", "time_s", "timeout_s", "seed", "strategy", "z3_version")


def read_screen(path: Path) -> dict[str, str]:
    """Instance path -> screen result ("sat", "unsat", "unknown", "killed" or "error")."""
    if not path.is_file():
        return {}
    with path.open(newline="", encoding="utf-8") as fh:
        return {row["path"]: row["result"] for row in csv.DictReader(fh)}


def screen_instances(texts: Mapping[str, str], out: Path, timeout_s: float = 10.0, workers: int = 4,
                     seed: int = 0, strategy: str = "default",
                     run: Callable[[str, SolverConfig], list[RunResult]] = run_z3,
                     log: Callable[[str], None] = print) -> dict[str, str]:
    """Run Z3 once on every instance not yet in `out`, `workers` at a time; return all results in `out`."""
    done = read_screen(out)
    todo = sorted(p for p in texts if p not in done)
    cfg = SolverConfig(timeout_s=timeout_s, seeds=(seed,), strategies=(strategy,))
    new_file = not out.is_file()
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("a", newline="", encoding="utf-8") as fh, ThreadPoolExecutor(max_workers=workers) as pool:
        writer = csv.DictWriter(fh, fieldnames=FIELDS, lineterminator="\n")
        if new_file:
            writer.writeheader()
        futures = {pool.submit(run, texts[path], cfg): path for path in todo}
        for i, future in enumerate(as_completed(futures), start=1):
            path = futures[future]
            r = future.result()[0]
            writer.writerow({"path": path, "result": r.result, "time_s": "" if r.time_s is None else round(r.time_s, 3),
                             "timeout_s": timeout_s, "seed": seed, "strategy": strategy,
                             "z3_version": z3.get_version_string()})
            fh.flush()
            log(f"[{i}/{len(todo)}] {path}: {r.result}")
    return read_screen(out)
