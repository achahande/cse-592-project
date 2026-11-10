"""SMT-LIB 2 serialization."""

from __future__ import annotations

from .formula import Formula


def to_smtlib(formula: Formula, status: str | None = None) -> str:
    """Render a formula as a QF_NIA SMT-LIB 2 script, one assertion per clause."""
    lines = ["(set-logic QF_NIA)"]
    if status is not None:
        lines.append(f"(set-info :status {status})")
    lines += [f"(declare-const {name} Int)" for name in formula.variables]
    lines += [f"(assert {clause.smt2()})" for clause in formula.clauses]
    lines.append("(check-sat)")
    return "\n".join(lines) + "\n"
