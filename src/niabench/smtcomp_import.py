"""Import selected SMT-LIB instances into the benchmark folder format.

Each subset is a named, reproducible selection from benchmarks/smtcomp/index.csv.
Instances are written to benchmarks/smtcomp/<subset>/<id>/ like the synthetic
benchmarks: the original file as formula.smt2, formula.txt (from our parser,
or through Z3 with renamed variables when the formula is outside our fragment),
and meta.json with the source and the instance's SMT-COMP history. Z3 verdicts
are added later by re-checking.
"""

from __future__ import annotations

import hashlib
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence

from .formula import Formula
from .readable import render_document
from .simplify import simplify_formula
from .smtcomp import SOLVED_SAT, UNSOLVED_SAT, UNSOLVED_UNKNOWN, Attempt, IndexRow, iter_archive
from .smtlib import from_smtlib_plain
from .z3_formula import load_z3, render_z3_document
from .storage import format_id, next_id, write_benchmark

SOURCE = "SMT-LIB 2025 release, non-incremental (https://zenodo.org/records/16740866), CC BY 4.0"
MATH_PROBLEMS = "20220315-MathProblems"
VERYMAX = "20170427-VeryMax"
ULTIMATE = "20230321-UltimateAutomizerSvcomp2023"


@dataclass(frozen=True)
class Subset:
    name: str
    description: str
    tiers: tuple[str, ...]
    families: tuple[str, ...]
    name_prefix: str = ""  # keep only instances whose file name starts with this
    sample: int | None = None  # random sample of this size (seeded); None keeps all
    max_bytes: int | None = None
    screened: str | None = None  # keep only instances with this result in the Z3 screen (see niabench.screen)


SUBSETS: dict[str, Subset] = {s.name: s for s in (
    Subset("math-unsolved", "MathProblems with status sat that no competition solver ever solved",
           tiers=(UNSOLVED_SAT,), families=(MATH_PROBLEMS,)),
    Subset("math-solved-cubes", "sums of three cubes (status sat) that some competition solver solved",
           tiers=(SOLVED_SAT,), families=(MATH_PROBLEMS,), name_prefix="STC_", sample=100),
    Subset("math-open", "MathProblems with status unknown that no competition solver ever solved",
           tiers=(UNSOLVED_UNKNOWN,), families=(MATH_PROBLEMS,)),
    Subset("real-ultimate", "UltimateAutomizer verification conditions (status unknown) no competition solver solved",
           tiers=(UNSOLVED_UNKNOWN,), families=(ULTIMATE,)),
    Subset("real-verymax", "VeryMax termination conditions (status sat, <= 20 KB) some competition solver solved "
           "but a single 10 s Z3 screen run did not", tiers=(SOLVED_SAT,), families=(VERYMAX,), max_bytes=20_000,
           screened="unknown"),
)}


def select(rows: Sequence[IndexRow], subset: Subset, seed: int = 0,
           screen: Mapping[str, str] | None = None) -> list[IndexRow]:
    """The subset's instances, sorted by path. Sampling depends only on the seed and the subset name.

    `screen` maps instance paths to Z3 screen results; it is required by subsets with `screened` set.
    """
    if subset.screened is not None and screen is None:
        raise ValueError(f"subset {subset.name!r} needs the Z3 screen results (run scripts/screen_z3.py first)")
    chosen = [
        r for r in rows
        if r.tier in subset.tiers
        and r.family in subset.families
        and r.path.rsplit("/", 1)[-1].startswith(subset.name_prefix)
        and (subset.max_bytes is None or (r.bytes is not None and r.bytes <= subset.max_bytes))
        and (subset.screened is None or screen.get(r.path) == subset.screened)
    ]
    chosen.sort(key=lambda r: r.path)
    if subset.sample is not None and len(chosen) > subset.sample:
        chosen = sorted(random.Random(f"{seed}-{subset.name}").sample(chosen, subset.sample), key=lambda r: r.path)
    return chosen


def read_instances(archive: Path, logic: str, paths: Sequence[str]) -> dict[str, str]:
    """The text of the given instances, read from the release archive in one pass."""
    wanted = set(paths)
    texts = {path: content.decode("utf-8") for path, _, content in iter_archive(archive, logic, wanted.__contains__)
             if content is not None}
    missing = wanted - set(texts)
    if missing:
        raise KeyError(f"{len(missing)} instances not found in {archive}, e.g. {sorted(missing)[0]}")
    return texts


def instance_meta(bench_id: int, subset: Subset, seed: int, logic: str, row: IndexRow,
                  attempts: Sequence[Attempt], smt2: str, formula_meta: dict | None) -> dict:
    meta = {
        "id": format_id(bench_id),
        "ground_truth": row.status,  # SMT-LIB :status; "unknown" may also be unsat
        "subset": {"name": subset.name, "description": subset.description, "seed": seed},
        "source": {
            "release": SOURCE,
            "logic": logic,
            "path": row.path,
            "family": row.family,
            "bytes": row.bytes,
            "sha256": hashlib.sha256(smt2.encode("utf-8")).hexdigest(),
            "smtlib_status": row.status,
            "asserts": row.asserts,
        },
        "competition": {
            "tier": row.tier,
            "attempts": row.attempts,
            "solves": row.solves,
            "best_solve_s": row.best_solve_s,
            "runs": [{"year": a.year, "solver": a.solver, "result": a.result, "wallclock_s": a.wallclock_s}
                     for a in sorted(attempts, key=lambda a: (a.year, a.solver))],
        },
    }
    if formula_meta is not None:
        meta["formula"] = formula_meta
    return meta


def readable_form(smt2: str, title: str) -> tuple[str | None, dict | None]:
    """formula.txt and meta.json["formula"] for an instance; (None, None) if neither our parser nor Z3 reads it."""
    try:
        formula: Formula = simplify_formula(from_smtlib_plain(smt2))
        return render_document(formula, title=title), {
            "num_vars": len(formula.variables),
            "num_clauses": len(formula.clauses),
            "max_degree": formula.degree(),
        }
    except ValueError:
        pass
    try:
        f = load_z3(smt2)
        return render_z3_document(f, title=title), {
            "parser": "z3",
            "num_vars": len(f.variables),
            "num_int_vars": len(f.int_names),
            "num_bool_vars": len(f.bool_names),
            "num_constraints": len(f.constraints),
            "variables": f.original,  # name in formula.txt -> name in formula.smt2
        }
    except ValueError:
        return None, None


def import_subset(archive: Path, logic: str, rows: Sequence[IndexRow], attempts: Mapping[str, Sequence[Attempt]],
                  subset: Subset, out_root: Path, seed: int = 0, screen: Mapping[str, str] | None = None) -> list[Path]:
    """Write the subset's instances to out_root/<subset name>/; the folder must be empty or absent."""
    out_dir = out_root / subset.name
    if next_id(out_dir) != 1:
        raise FileExistsError(f"{out_dir} already has benchmarks; delete it to re-import")
    chosen = select(rows, subset, seed, screen)
    texts = read_instances(archive, logic, [r.path for r in chosen])
    folders = []
    for bench_id, row in enumerate(chosen, start=1):
        smt2 = texts[row.path]
        readable, formula_meta = readable_form(smt2, title=f"Benchmark {format_id(bench_id)}")
        meta = instance_meta(bench_id, subset, seed, logic, row, attempts.get(row.path, []), smt2, formula_meta)
        folders.append(write_benchmark(out_dir, bench_id, smt2, readable, meta))
    return folders
