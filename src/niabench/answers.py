"""Checking an answer (an assignment of values to variables) against a benchmark.

Formulas in our own fragment are checked with Formula.evaluate under the
variable names in formula.smt2; other SMT-LIB formulas through Z3, under the
renamed variables x1, x2, ... and b1, b2, ... that formula.txt shows.
"""

from __future__ import annotations

import re
from typing import Mapping

from .smtlib import from_smtlib_plain
from .z3_formula import failed_constraints_z3, load_z3

_ASSIGNMENT = re.compile(r"^\s*([A-Za-z_][\w.]*)\s*=\s*(-?\d+|true|false)\s*$", re.MULTILINE)


def parse_answer(text: str) -> dict[str, int | bool]:
    """Values from lines of the form `name = value` (an integer, true or false); a later line wins."""
    return {name: (value == "true") if value in ("true", "false") else int(value)
            for name, value in _ASSIGNMENT.findall(text)}


def failed_constraints(smt2: str, values: Mapping[str, int | bool]) -> list[int]:
    """Numbers (1-based, as in formula.txt) of the constraints the values violate; empty means solved.

    Raises ValueError if a variable has no value.
    """
    try:
        formula = from_smtlib_plain(smt2)
    except ValueError:
        return failed_constraints_z3(load_z3(smt2), values)
    missing = sorted(set(formula.variables) - set(values))
    if missing:
        raise ValueError(f"no value for {', '.join(missing)}")
    return [i for i, clause in enumerate(formula.clauses, start=1) if not clause.evaluate(values)]
