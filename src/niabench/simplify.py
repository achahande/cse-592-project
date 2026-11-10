"""Light, structure-preserving arithmetic simplification.

Folds constant subterms, removes identities (t+0, 1*t, ...), puts constant
coefficients first and turns `t + (-c)` into `t - c`. It deliberately does
NOT expand products: factored structure such as (a - b)·(c - d) = k is often
what makes a model guessable, so it is kept.
"""

from __future__ import annotations

from dataclasses import replace

from .formula import Atom, BinOp, Clause, Const, Formula, Literal, Term


def _is_const(t: Term, value: int | None = None) -> bool:
    return isinstance(t, Const) and (value is None or t.value == value)


def simplify_term(t: Term) -> Term:
    """Return an equivalent, simpler term (same value under every assignment)."""
    if not isinstance(t, BinOp):
        return t
    op, left, right = t.op, simplify_term(t.left), simplify_term(t.right)

    if isinstance(left, Const) and isinstance(right, Const):
        return Const(BinOp(op, left, right).evaluate({}))

    if op == "+":
        if _is_const(left, 0):
            return right
        if _is_const(right, 0):
            return left
        if isinstance(left, Const):  # constants last: 5 + x -> x + 5
            return simplify_term(BinOp("+", right, left))
        if isinstance(right, Const) and right.value < 0:
            return BinOp("-", left, Const(-right.value))
    elif op == "-":
        if _is_const(right, 0):
            return left
        if isinstance(right, Const) and right.value < 0:
            return BinOp("+", left, Const(-right.value))
    elif op == "*":
        if _is_const(left, 0) or _is_const(right, 0):
            return Const(0)
        if _is_const(left, 1):
            return right
        if _is_const(right, 1):
            return left
        if isinstance(right, Const):  # coefficient first: x*3 -> 3*x
            left, right = right, left
        if isinstance(left, Const) and isinstance(right, BinOp) and right.op == "*" and isinstance(right.left, Const):
            return simplify_term(BinOp("*", Const(left.value * right.left.value), right.right))
    elif op in ("div", "mod"):
        divisor = right.value  # always a non-zero constant
        if op == "mod" and abs(divisor) == 1:
            return Const(0)
        if op == "div" and divisor == 1:
            return left
        if op == "div" and divisor == -1:
            return simplify_term(BinOp("*", Const(-1), left))

    return BinOp(op, left, right)


def simplify_formula(formula: Formula) -> Formula:
    """Simplify every term of every atom; the Boolean structure is unchanged."""
    def atom(a: Atom) -> Atom:
        return replace(a, lhs=simplify_term(a.lhs), rhs=simplify_term(a.rhs))

    clauses = tuple(
        Clause(tuple(Literal(atom(lit.atom), lit.negated) for lit in clause.literals))
        for clause in formula.clauses
    )
    return Formula(formula.variables, clauses)
