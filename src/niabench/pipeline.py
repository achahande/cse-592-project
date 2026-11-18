"""End-to-end pipeline: generate → filter with Z3 → stratify → save."""

from __future__ import annotations

import hashlib
import json
import random
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable

import z3

from . import __version__
from .config import GenConfig
from .enumeration import enumerate_box
from .generator import generate
from .readable import render_clause, render_document
from .smtlib import to_smtlib
from .solver import SolverConfig, run_z3, verdict
from .storage import META_FILE, UNKNOWN_TAG, folder_name, format_id, next_id, parse_id, read_benchmark, write_benchmark


@dataclass(frozen=True)
class PipelineConfig:
    gen: GenConfig = field(default_factory=GenConfig)
    solver: SolverConfig = field(default_factory=SolverConfig)
    enum_bound: int = 20
    enum_max_points: int = 200_000
    # Z3-unknown formulas are always kept; Z3-solved ones are kept with this probability
    # (0 = only unsolved, 1 = everything).
    solved_fraction: float = 0.0

    def __post_init__(self) -> None:
        if not 0.0 <= self.solved_fraction <= 1.0:
            raise ValueError("solved_fraction must be in [0, 1]")


@dataclass
class Stats:
    attempts: int = 0
    kept_unsolved: int = 0
    kept_solved: int = 0
    kept_error: int = 0  # a Z3 run crashed and none decided; not counted as solved or unsolved
    duplicates: int = 0
    by_verdict: dict[str, int] = field(default_factory=dict)

    @property
    def kept(self) -> int:
        return self.kept_unsolved + self.kept_solved + self.kept_error


def _meta(bench_id: int, attempt_seed: str, cfg: PipelineConfig, formula, sigma, runs, enum) -> dict:
    return {
        "id": format_id(bench_id),
        "ground_truth": "sat",  # satisfiable by construction
        "z3_verdict": verdict(runs),
        "z3_timeout_s": cfg.solver.timeout_s,  # per run; "unknown" only means "not within this"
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
            "readable": [render_clause(c) for c in formula.clauses],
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
    keep_rng = random.Random(f"{seed}-keep")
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
        solved = result != "unknown"
        if solved and keep_rng.random() >= cfg.solved_fraction:
            log(f"attempt {stats.attempts}: z3 {result}, discarded")
            continue

        enum = enumerate_box(formula, cfg.enum_bound, cfg.enum_max_points)
        meta = _meta(bench_id, attempt_seed, cfg, formula, sigma, runs, enum)
        readable = render_document(formula, title=f"Benchmark {format_id(bench_id)}")
        folder = write_benchmark(out_dir, bench_id, smt2, readable, meta, tag=None if solved else UNKNOWN_TAG)
        log(f"attempt {stats.attempts}: z3 {result}, {enum.stratum} → {folder}")
        bench_id += 1
        if result == "error":
            stats.kept_error += 1
        elif solved:
            stats.kept_solved += 1
        else:
            stats.kept_unsolved += 1

    return stats


def solver_config_from_meta(meta: dict) -> SolverConfig:
    """The solver settings a benchmark was originally checked with."""
    runs = meta["z3"]["runs"]
    return SolverConfig(
        timeout_s=meta["z3"]["timeout_s"],
        seeds=tuple(sorted({r["seed"] for r in runs})),
        strategies=tuple(dict.fromkeys(r["strategy"] for r in runs)),
    )


def recheck(folder: Path, solver: SolverConfig | None = None) -> tuple[str | None, str, Path]:
    """Run Z3 on an existing benchmark; update meta.json and the -unknown folder tag.

    Uses the benchmark's original solver settings unless `solver` is given; a benchmark
    never checked before (e.g. an imported SMT-LIB instance) needs `solver`.
    Returns (old verdict or None if never checked, new verdict, folder path after any rename).
    """
    smt2, meta = read_benchmark(folder)
    if solver is None:
        if "z3" not in meta:
            raise ValueError(f"{folder} was never checked with Z3; pass the solver settings")
        solver = solver_config_from_meta(meta)
    runs = run_z3(smt2, solver)
    old, new = meta.get("z3_verdict"), verdict(runs)
    meta["z3_verdict"] = new
    meta["z3_timeout_s"] = solver.timeout_s
    meta.setdefault("z3", {}).update(version=z3.get_version_string(), timeout_s=solver.timeout_s, verdict=new,
                                     runs=[r.to_dict() for r in runs])
    (folder / META_FILE).write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    target = folder.with_name(folder_name(parse_id(folder.name), UNKNOWN_TAG if new == "unknown" else None))
    if target != folder:
        folder.rename(target)
    return old, new, target
