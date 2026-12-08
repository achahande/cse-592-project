"""SMT-LIB 2 serialization and parsing.

The parser covers the QF_NIA fragment this package writes (declare-const,
assert, and/or/not, = distinct < <= > >=, + - * div mod). It is not a general
SMT-LIB parser: `let`, define-fun, push/pop etc. are rejected.
"""

from __future__ import annotations

import re
from functools import reduce

from .formula import Atom, BinOp, Clause, Const, Formula, Literal, Term, Var

SExpr = str | list


def to_smtlib(formula: Formula, status: str | None = None) -> str:
    """Render a formula as a QF_NIA SMT-LIB 2 script, one assertion per clause."""
    lines = ["(set-logic QF_NIA)"]
    if status is not None:
        lines.append(f"(set-info :status {status})")
    lines += [f"(declare-const {name} Int)" for name in formula.variables]
    lines += [f"(assert {clause.smt2()})" for clause in formula.clauses]
    lines.append("(check-sat)")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- parsing


def _tokenize(text: str) -> list[str]:
    text = re.sub(r";[^\n]*", "", text)  # comments
    return re.findall(r"\(|\)|[^\s()]+", text)


def _read_sexprs(tokens: list[str]) -> list[SExpr]:
    stack: list[list] = [[]]
    for tok in tokens:
        if tok == "(":
            stack.append([])
        elif tok == ")":
            if len(stack) == 1:
                raise ValueError("unbalanced ')'")
            done = stack.pop()
            stack[-1].append(done)
        else:
            stack[-1].append(tok)
    if len(stack) != 1:
        raise ValueError("unbalanced '('")
    return stack[0]


def _term(e: SExpr, variables: set[str]) -> Term:
    if isinstance(e, str):
        if e.isdigit():
            return Const(int(e))
        if e in variables:
            return Var(e)
        raise ValueError(f"unknown symbol {e!r}")
    op, *args = e
    terms = [_term(a, variables) for a in args]
    if op == "-" and len(terms) == 1:
        t = terms[0]
        return Const(-t.value) if isinstance(t, Const) else BinOp("*", Const(-1), t)
    if op in ("+", "-", "*") and len(terms) >= 2:
        return reduce(lambda a, b: BinOp(op, a, b), terms)
    if op in ("div", "mod") and len(terms) == 2:
        return BinOp(op, *terms)
    raise ValueError(f"unsupported term {e!r}")


def _atom(e: list, variables: set[str]) -> Atom:
    if len(e) != 3:
        raise ValueError(f"only binary relations are supported: {e!r}")
    rel, lhs, rhs = e[0], _term(e[1], variables), _term(e[2], variables)
    if rel == "distinct":
        return Atom("!=", lhs, rhs)
    if rel in (">", ">="):
        return Atom("<" if rel == ">" else "<=", rhs, lhs)
    return Atom(rel, lhs, rhs)


def _literal(e: SExpr, variables: set[str]) -> Literal:
    if isinstance(e, list) and e[0] == "not":
        return Literal(_atom(e[1], variables), negated=True)
    return Literal(_atom(e, variables))


def _clauses(e: SExpr, variables: set[str]) -> list[Clause]:
    if isinstance(e, list) and e[0] == "and":
        return [c for sub in e[1:] for c in _clauses(sub, variables)]
    if isinstance(e, list) and e[0] == "or":
        return [Clause(tuple(_literal(sub, variables) for sub in e[1:]))]
    return [Clause((_literal(e, variables),))]


def from_smtlib(text: str) -> Formula:
    """Parse a QF_NIA script in the fragment written by `to_smtlib`."""
    variables: list[str] = []
    clauses: list[Clause] = []
    for cmd in _read_sexprs(_tokenize(text)):
        if not isinstance(cmd, list) or not cmd:
            raise ValueError(f"unexpected top-level item {cmd!r}")
        head = cmd[0]
        if head == "declare-const":
            if cmd[2] != "Int":
                raise ValueError(f"only Int variables are supported: {cmd!r}")
            variables.append(cmd[1])
        elif head == "declare-fun":
            if cmd[2] != [] or cmd[3] != "Int":
                raise ValueError(f"only Int constants are supported: {cmd!r}")
            variables.append(cmd[1])
        elif head == "assert":
            clauses += _clauses(cmd[1], set(variables))
        elif head in ("set-logic", "set-info", "set-option", "check-sat", "exit", "get-model"):
            continue
        else:
            raise ValueError(f"unsupported command {head!r}")
    return Formula(tuple(variables), tuple(clauses))


_PLAIN_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def from_smtlib_plain(text: str) -> Formula:
    """`from_smtlib`, but only for formulas whose variable names are plain identifiers.

    Raises ValueError for names such as |ULTIMATE.start_main_~y~0#1|. Callers then fall
    back to the Z3 reader, which renames variables to x1, x2, ... . This keeps tool and
    program names out of prompts and readable files, and makes the prompt, formula.txt
    and the answer checker use the same names.
    """
    formula = from_smtlib(text)
    odd = [v for v in formula.variables if not _PLAIN_NAME.fullmatch(v)]
    if odd:
        raise ValueError(f"variable names are not plain identifiers: {odd[:3]}")
    return formula
