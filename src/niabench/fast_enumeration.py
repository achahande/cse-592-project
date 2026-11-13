"""Vectorized bounded enumeration, the brute-force baseline for larger boxes.

Same search space as enumeration.enumerate_box (every point with |x_i| <= bound)
but evaluated with numpy one slice at a time, which is orders of magnitude
faster, so boxes of 10^8 points and more are practical. The search grows the
bound by doubling (1, 2, 4, ...), so small solutions are found quickly; a
solution is returned as soon as a slice contains one.

Arithmetic is in 64-bit integers. Before searching, a bound on the magnitude
of every intermediate value is computed; a box where values could overflow is
refused rather than searched with wrong results.
"""

from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from .formula import Atom, Clause, Const, Formula, Literal, Term, Var
from .smtlib import from_smtlib
from .storage import META_FILE, read_benchmark

INT64_SAFE = 2**62
MAX_SLICE = 2**24  # points evaluated at once; larger boxes would not fit in memory
MAX_DIMENSIONS = 32  # numpy arrays have at most 64 dimensions


@dataclass
class FastEnumerationResult:
    bound: int  # largest bound fully searched (-1: none), or where the solution was found
    points_checked: int
    complete: bool  # the whole box up to `bound` was searched, or a solution was found
    solution: dict[str, int] | None
    time_s: float

    def to_dict(self) -> dict:
        return asdict(self)


def magnitude_bound(term: Term, bound: int) -> int:
    """An upper bound on |term| and on every intermediate value, for |x_i| <= bound."""
    if isinstance(term, Var):
        return bound
    if isinstance(term, Const):
        return abs(term.value)
    left, right = magnitude_bound(term.left, bound), magnitude_bound(term.right, bound)
    if term.op in ("+", "-"):
        return left + right
    if term.op == "*":
        return left * right
    if term.op == "div":
        return left
    return max(left, abs(term.right.value))  # mod: the remainder, or the dividend while computing it


def formula_magnitude_bound(formula: Formula, bound: int) -> int:
    return max(magnitude_bound(t, bound) for c in formula.clauses for lit in c.literals
               for t in (lit.atom.lhs, lit.atom.rhs))


def _term(t: Term, env: dict):
    if isinstance(t, Var):
        return env[t.name]
    if isinstance(t, Const):
        return t.value
    a, b = _term(t.left, env), _term(t.right, env)
    if t.op == "+":
        return a + b
    if t.op == "-":
        return a - b
    if t.op == "*":
        return a * b
    remainder = a % abs(b)  # numpy follows Python: the result has the divisor's sign, so it is in [0, |b|)
    return remainder if t.op == "mod" else (a - remainder) // b


def _atom(a: Atom, env: dict):
    lhs, rhs = _term(a.lhs, env), _term(a.rhs, env)
    if a.relation == "=":
        return lhs == rhs
    if a.relation == "!=":
        return lhs != rhs
    if a.relation == "<":
        return lhs < rhs
    return lhs <= rhs


def _literal(lit: Literal, env: dict):
    value = _atom(lit.atom, env)
    return ~value if lit.negated else value


def _clause(c: Clause, env: dict):
    value = _literal(c.literals[0], env)
    for lit in c.literals[1:]:
        value = value | _literal(lit, env)
    return value


def evaluate_array(formula: Formula, env: dict):
    """Truth values of the formula on numpy arrays of variable values (broadcast together)."""
    value = _clause(formula.clauses[0], env)
    for c in formula.clauses[1:]:
        value = value & _clause(c, env)
    return value


def enumerate_fast(formula: Formula, bound: int, max_points: int | None = None) -> FastEnumerationResult:
    """Search |x_i| <= bound with doubling bounds; stop at the first solution or after max_points.

    Each round searches only the points not covered by the previous, smaller box.
    """
    import numpy as np  # optional dependency: pip install -e ".[baseline]"

    if formula_magnitude_bound(formula, bound) >= INT64_SAFE:
        raise OverflowError(f"values could exceed 64 bits within |x_i| <= {bound}; use a smaller bound")
    start = time.perf_counter()
    first, others = formula.variables[0], formula.variables[1:]
    checked, searched, b = 0, -1, 0  # [-searched, searched]^n is done (none yet)
    while True:
        if len(others) > MAX_DIMENSIONS or (2 * b + 1) ** len(others) > MAX_SLICE:  # too many variables
            return FastEnumerationResult(searched, checked, False, None, time.perf_counter() - start)
        values = np.arange(-b, b + 1, dtype=np.int64)
        grids = np.meshgrid(*([values] * len(others)), indexing="ij", sparse=True) if others else []
        shape = [len(values)] * len(others)
        outside = np.zeros(shape, dtype=bool)
        for grid in grids:
            outside = outside | (np.abs(grid) > searched)
        for x1 in sorted(range(-b, b + 1), key=abs):
            new = outside if abs(x1) <= searched else np.ones(shape, dtype=bool)
            count = int(new.sum())
            if count == 0:
                continue
            env = {first: np.int64(x1), **dict(zip(others, grids))}
            hits = np.broadcast_to(evaluate_array(formula, env), shape) & new
            checked += count
            if hits.any():
                index = np.argwhere(hits)[0]
                solution = {first: x1, **{v: int(values[i]) for v, i in zip(others, index)}}
                if not formula.evaluate(solution):  # exact re-check in Python integers
                    raise AssertionError(f"vectorized evaluation disagrees at {solution}")
                return FastEnumerationResult(b, checked, True, solution, time.perf_counter() - start)
            if max_points is not None and checked >= max_points:
                return FastEnumerationResult(searched, checked, False, None, time.perf_counter() - start)
        searched = b
        if b >= bound:
            return FastEnumerationResult(bound, checked, True, None, time.perf_counter() - start)
        b = min(bound, max(1, 2 * b))


def baseline_folder(folder: Path, bound: int, max_points: int | None = None) -> dict:
    """Run the baseline on a benchmark folder and store the result in meta.json as `enumeration_baseline`."""
    smt2, meta = read_benchmark(folder)
    record: dict = {"bound_requested": bound, "max_points": max_points}
    try:
        record.update(enumerate_fast(from_smtlib(smt2), bound, max_points).to_dict())
    except (ValueError, OverflowError) as exc:  # outside our parser's fragment, or too large for 64 bits
        record["error"] = str(exc)
    meta["enumeration_baseline"] = record
    (folder / META_FILE).write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return record
