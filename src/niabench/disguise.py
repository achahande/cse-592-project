"""Disguise a formula by an invertible integer change of variables.

The original variables x are replaced by x = M·y, where M is an integer matrix
with an integer inverse (|det M| = 1). This maps integer solutions one-to-one:
y solves the disguised formula exactly when M·y solves the original. Every term
is then expanded into a sum of monomials, so the original shape (for example
"x^3 + y^3 + z^3 = 42") can no longer be recognised, while answers stay exactly
checkable and can be translated back with M.

Used to separate recalling a published solution from finding one: a model the
LLM recalls for the original should not carry over to the disguised version.
Only +, - and * are supported (no div or mod).
"""

from __future__ import annotations

import json
import random
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path

from .formula import Atom, BinOp, Clause, Const, Formula, Literal, Term, Var
from .readable import render_document
from .sampling import variable_names
from .smtlib import from_smtlib, to_smtlib
from .storage import META_FILE, format_id, parse_id, read_benchmark, write_benchmark

Monomial = tuple[str, ...]  # sorted variable names, repeated by power; () is the constant
Polynomial = dict[Monomial, int]
Matrix = list[list[int]]

SHEAR_COEFFICIENTS = (-2, -1, 1, 2)


@dataclass
class Disguise:
    """x[i] = sum_j matrix[i][j] * y[j], where x are the original and y the new variables."""

    original: tuple[str, ...]
    new: tuple[str, ...]
    matrix: Matrix
    inverse: Matrix

    def to_original(self, y: dict[str, int]) -> dict[str, int]:
        values = [y[name] for name in self.new]
        return {x: sum(m * v for m, v in zip(row, values)) for x, row in zip(self.original, self.matrix)}

    def to_new(self, x: dict[str, int]) -> dict[str, int]:
        values = [x[name] for name in self.original]
        return {y: sum(m * v for m, v in zip(row, values)) for y, row in zip(self.new, self.inverse)}


def random_unimodular(n: int, rng: random.Random, max_tries: int = 100) -> tuple[Matrix, Matrix]:
    """A random integer matrix M and its integer inverse, built from shears and a signed permutation.

    For n >= 2, every row of M has at least two non-zero entries, so every
    original variable becomes a mix of new ones.
    """
    for _ in range(max_tries):
        m = [[int(i == j) for j in range(n)] for i in range(n)]
        inv = [row[:] for row in m]
        sources = rng.sample(range(n), n) if n >= 2 else []
        for i in sources:  # one shear from every variable, so every row gets mixed
            j = rng.choice([k for k in range(n) if k != i])
            c = rng.choice(SHEAR_COEFFICIENTS)
            for row in m:  # column j += c * column i
                row[j] += c * row[i]
            inv[i] = [a - c * b for a, b in zip(inv[i], inv[j])]  # row i -= c * row j
        perm = list(range(n))
        rng.shuffle(perm)
        signs = [rng.choice((-1, 1)) for _ in range(n)]
        m = [[signs[k] * row[perm[k]] for k in range(n)] for row in m]
        inv = [[signs[k] * v for v in inv[perm[k]]] for k in range(n)]
        if n < 2 or all(sum(v != 0 for v in row) >= 2 for row in m):
            return m, inv
    raise RuntimeError(f"no sufficiently mixing {n}x{n} matrix after {max_tries} tries")


def _add(p: Polynomial, q: Polynomial, sign: int = 1) -> Polynomial:
    out = defaultdict(int, p)
    for mono, c in q.items():
        out[mono] += sign * c
    return {mono: c for mono, c in out.items() if c != 0}


def _mul(p: Polynomial, q: Polynomial) -> Polynomial:
    out: defaultdict[Monomial, int] = defaultdict(int)
    for m1, c1 in p.items():
        for m2, c2 in q.items():
            out[tuple(sorted(m1 + m2))] += c1 * c2
    return {mono: c for mono, c in out.items() if c != 0}


def expand(term: Term, substitution: dict[str, Polynomial]) -> Polynomial:
    """Expand a term into monomials, replacing each variable by its polynomial."""
    if isinstance(term, Const):
        return {(): term.value} if term.value else {}
    if isinstance(term, Var):
        return substitution[term.name]
    if term.op in ("div", "mod"):
        raise ValueError("disguising div/mod is not supported")
    left, right = expand(term.left, substitution), expand(term.right, substitution)
    if term.op == "+":
        return _add(left, right)
    if term.op == "-":
        return _add(left, right, -1)
    return _mul(left, right)


def _monomial_term(mono: Monomial) -> Term:
    term: Term = Var(mono[0])
    for name in mono[1:]:
        term = BinOp("*", term, Var(name))
    return term


def polynomial_term(p: Polynomial) -> Term:
    """A term for a polynomial: monomials by decreasing degree, coefficient first."""
    if not p:
        return Const(0)
    term: Term | None = None
    for mono in sorted(p, key=lambda m: (-len(m), m)):
        c = p[mono]
        coefficient = c if term is None else abs(c)
        if not mono:
            piece: Term = Const(coefficient)
        elif coefficient == 1:
            piece = _monomial_term(mono)
        else:
            piece = BinOp("*", Const(coefficient), _monomial_term(mono))
        if term is None:
            term = piece
        else:
            term = BinOp("+" if c > 0 else "-", term, piece)
    return term


def _disguise_atom(atom: Atom, substitution: dict[str, Polynomial]) -> Atom:
    """lhs REL rhs  ->  (non-constant part of lhs - rhs) REL -(constant part)."""
    p = _add(expand(atom.lhs, substitution), expand(atom.rhs, substitution), -1)
    constant = p.pop((), 0)
    return Atom(atom.relation, polynomial_term(p), Const(-constant))


def disguise(formula: Formula, rng: random.Random) -> tuple[Formula, Disguise]:
    """The disguised formula over new variables x1..xn, and the change of variables."""
    n = len(formula.variables)
    matrix, inverse = random_unimodular(n, rng)
    new = variable_names(n)
    substitution = {
        x: {(y,): c for y, c in zip(new, row) if c != 0}
        for x, row in zip(formula.variables, matrix)
    }
    clauses = tuple(
        Clause(tuple(Literal(_disguise_atom(lit.atom, substitution), lit.negated) for lit in clause.literals))
        for clause in formula.clauses
    )
    return Formula(new, clauses), Disguise(formula.variables, new, matrix, inverse)


def disguise_folder(source: Path, out_root: Path, seed: int = 0) -> Path:
    """Write a disguised copy of a benchmark folder to out_root/<same id>/ (untagged, no Z3 results).

    The change of variables depends only on the seed, the source subset name and the benchmark id.
    """
    smt2, meta = read_benchmark(source)
    bench_id = parse_id(source.name)
    formula = from_smtlib(smt2)
    disguised, change = disguise(formula, random.Random(f"{seed}-{source.parent.name}-{bench_id}"))
    status = meta.get("ground_truth")
    new_meta = {
        "id": format_id(bench_id),
        "ground_truth": status,
        "disguise_of": f"{source.parent.name}/{format_id(bench_id)}",
        "disguise": {"seed": seed, **asdict(change)},
        "formula": {
            "num_vars": len(disguised.variables),
            "num_clauses": len(disguised.clauses),
            "max_degree": disguised.degree(),
        },
    }
    for key in ("subset", "source", "competition"):
        if key in meta:
            new_meta[key] = meta[key]
    readable = render_document(disguised, title=f"Benchmark {format_id(bench_id)}")
    return write_benchmark(out_root, bench_id, to_smtlib(disguised, status=status), readable, new_meta)


def load_disguise(folder: Path) -> Disguise:
    d = json.loads((folder / META_FILE).read_text(encoding="utf-8"))["disguise"]
    return Disguise(tuple(d["original"]), tuple(d["new"]), d["matrix"], d["inverse"])
