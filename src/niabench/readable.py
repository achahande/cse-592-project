"""Human- and LLM-readable rendering of formulas.

Infix notation with minimal parentheses, `x^2` for repeated factors and one
numbered constraint per clause, e.g.

    (x1 - x3*(x2 - x3)) * (x1 - 3*x2 - x3 - 5) = -377
"""

from __future__ import annotations

from collections import Counter

from .formula import Atom, BinOp, Clause, Const, Formula, Literal, Term, Var

# Binding strength of a rendered term, used to decide where parentheses are needed.
_ADD = 1  # a + b, a - b
_NEG = 2  # starts with a minus sign: -5, -3*x
_MUL = 3  # a*b
_ATOM = 4  # variables, non-negative constants, div(...), mod(...)

_RELATION = {"=": "=", "!=": "!=", "<": "<", "<=": "<="}


def _monomial(t: Term) -> tuple[int, Counter] | None:
    """(coefficient, variable powers) if t is a product of variables and constants only."""
    if isinstance(t, Var):
        return 1, Counter({t.name: 1})
    if isinstance(t, Const):
        return t.value, Counter()
    if isinstance(t, BinOp) and t.op == "*":
        left, right = _monomial(t.left), _monomial(t.right)
        if left is not None and right is not None:
            return left[0] * right[0], left[1] + right[1]
    return None


def _render_monomial(coef: int, powers: Counter) -> tuple[str, int]:
    factors = "*".join(name if p == 1 else f"{name}^{p}" for name, p in sorted(powers.items()))
    if coef == 1:
        return factors, (_MUL if "*" in factors or "^" in factors else _ATOM)
    if coef == -1:
        return f"-{factors}", _NEG
    return f"{coef}*{factors}", (_NEG if coef < 0 else _MUL)


def _wrap(rendered: tuple[str, int], needs_parens: bool) -> str:
    return f"({rendered[0]})" if needs_parens else rendered[0]


def _render(t: Term) -> tuple[str, int]:
    if isinstance(t, Var):
        return t.name, _ATOM
    if isinstance(t, Const):
        return str(t.value), (_NEG if t.value < 0 else _ATOM)

    if t.op in ("div", "mod"):
        return f"{t.op}({_render(t.left)[0]}, {_render(t.right)[0]})", _ATOM

    if t.op == "*":
        mono = _monomial(t)
        if mono is not None and mono[1]:
            return _render_monomial(*mono)
        left, right = _render(t.left), _render(t.right)
        text = f"{_wrap(left, left[1] == _ADD)}*{_wrap(right, right[1] <= _NEG)}"
        return text, (_NEG if text.startswith("-") else _MUL)

    left, right = _render(t.left), _render(t.right)
    if t.op == "+":
        return f"{left[0]} + {_wrap(right, right[1] == _NEG)}", _ADD
    return f"{left[0]} - {_wrap(right, right[1] <= _NEG)}", _ADD


def render_term(t: Term) -> str:
    return _render(t)[0]


def render_atom(a: Atom) -> str:
    return f"{render_term(a.lhs)} {_RELATION[a.relation]} {render_term(a.rhs)}"


def render_literal(lit: Literal) -> str:
    return f"not ({render_atom(lit.atom)})" if lit.negated else render_atom(lit.atom)


def render_clause(clause: Clause) -> str:
    return "  or  ".join(render_literal(lit) for lit in clause.literals)


def _uses_division(t: Term) -> bool:
    return isinstance(t, BinOp) and (t.op in ("div", "mod") or _uses_division(t.left) or _uses_division(t.right))


DIVISION_NOTE = "div/mod are Euclidean: mod(a, c) is in [0, |c|) and a = c*div(a, c) + mod(a, c)."


def uses_division(formula: Formula) -> bool:
    return any(_uses_division(t) for c in formula.clauses for lit in c.literals for t in (lit.atom.lhs, lit.atom.rhs))


def render_constraints(formula: Formula) -> str:
    """The clauses as numbered lines: "1. ...", "2. ..."."""
    return "\n".join(f"{i}. {render_clause(c)}" for i, c in enumerate(formula.clauses, start=1))


def render_document(formula: Formula, title: str | None = None) -> str:
    """A self-contained text version of the formula: header comments plus numbered constraints."""
    lines = []
    if title:
        lines.append(f"# {title}")
    lines.append(f"# Variables: {', '.join(formula.variables)} (integers)")
    lines.append("# Every numbered constraint must hold.")
    if uses_division(formula):
        lines.append(f"# {DIVISION_NOTE}")
    lines += ["", render_constraints(formula)]
    return "\n".join(lines) + "\n"
