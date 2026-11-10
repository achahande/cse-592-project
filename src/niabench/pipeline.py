"""End-to-end pipeline: generate → filter with Z3 → stratify → save."""

from __future__ import annotations

import hashlib
import random
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable

import z3

from . import __version__
from .config import GenConfig
from .enumeration import enumerate_box
from .generator import generate
from .smtlib import to_smtlib
from .solver import SolverConfig, run_z3, verdict
from .storage import format_id, next_id, write_benchmark

KEEP_POLICIES = ("unknown", "all")


@dataclass(frozen=True)
class PipelineConfig:
    gen: GenConfig = field(default_factory=GenConfig)
    solver: SolverConfig = field(default_factory=SolverConfig)
    enum_bound: int = 20
    enum_max_points: int = 200_000
    keep: str = "unknown"  # "unknown": keep only formulas Z3 never decides; "all": keep everything

    def __post_init__(self) -> None:
        if self.keep not in KEEP_POLICIES:
            raise ValueError(f"keep must be one of {KEEP_POLICIES}")


@dataclass
class Stats:
    attempts: int = 0
    kept: int = 0
    duplicates: int = 0
    by_verdict: dict[str, int] = field(default_factory=dict)


def _meta(bench_id: int, attempt_seed: str, cfg: PipelineConfig, formula, sigma, runs, enum) -> dict:
    return {
        "id": format_id(bench_id),
        "status": "sat",  # satisfiable by construction
        "planted_model": sigma,
        "generator": {
            "version": __version__,
            "seed": attempt_seed,
            "config": asdict(cfg.gen),
        },
        "formula": {
            "num_vars": len(formula.variables),
            "num_clauses": len(formula.clauses),
            "max_degree": formula.degree(),
            "infix": formula.infix_clauses(),
        },
        "z3": {
            "version": z3.get_version_string(),
            "timeout_s": cfg.solver.timeout_s,
            "verdict": verdict(runs),
            "runs": [r.to_dict() for r in runs],
        },
        "enumeration": enum.to_dict(),
    }


def run(
    out_dir: Path,
    count: int,
    cfg: PipelineConfig,
    seed: int = 0,
    max_attempts: int | None = None,
    log: Callable[[str], None] = print,
) -> Stats:
    """Generate candidates until `count` benchmarks are kept or attempts run out.

    Each attempt is seeded with "<seed>-<attempt>", so runs are reproducible.
    """
    max_attempts = max_attempts if max_attempts is not None else 100 * count
    stats = Stats()
    seen: set[str] = set()
    bench_id = next_id(out_dir)

    while stats.kept < count and stats.attempts < max_attempts:
        attempt_seed = f"{seed}-{stats.attempts}"
        stats.attempts += 1
        formula, sigma = generate(cfg.gen, random.Random(attempt_seed))
        smt2 = to_smtlib(formula, status="sat")

        digest = hashlib.sha256(smt2.encode()).hexdigest()
        if digest in seen:
            stats.duplicates += 1
            continue
        seen.add(digest)

        runs = run_z3(smt2, cfg.solver)
        result = verdict(runs)
        stats.by_verdict[result] = stats.by_verdict.get(result, 0) + 1
        if cfg.keep == "unknown" and result != "unknown":
            log(f"attempt {stats.attempts}: z3 {result}, discarded")
            continue

        enum = enumerate_box(formula, cfg.enum_bound, cfg.enum_max_points)
        meta = _meta(bench_id, attempt_seed, cfg, formula, sigma, runs, enum)
        folder = write_benchmark(out_dir, bench_id, smt2, meta)
        log(f"attempt {stats.attempts}: z3 {result}, {enum.stratum} → {folder}")
        bench_id += 1
        stats.kept += 1

    return stats
