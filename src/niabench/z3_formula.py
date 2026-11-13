"""Reading, rendering and checking SMT-LIB formulas outside our own fragment, via Z3.

Real benchmarks use `let`, nested Boolean structure, `ite`, Boolean variables and
names such as |ULTIMATE.start_main_~y~0#1|, which niabench.smtlib does not read.
Here Z3 parses the file; variables are renamed to x1, x2, ... (integers) and
b1, b2, ... (Booleans) in order of first appearance, top-level conjunctions are
split into numbered constraints, and the result is rendered in the same infix
style as formula.txt. Answers are checked by substituting values and letting Z3
simplify every constraint to true.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping

import z3

from .readable import DIVISION_NOTE

MAX_RENDERED_CHARS = 200_000  # `let` sharing can make the expanded text explode; refuse beyond this

_ATOM, _NEG, _MUL, _ADD, _CMP, _NOT, _AND, _OR, _IMPLIES = 8, 7, 6, 5, 4, 3, 2, 1, 0
_COMPARISONS = {z3.Z3_OP_LT: "<", z3.Z3_OP_LE: "<=", z3.Z3_OP_GT: ">", z3.Z3_OP_GE: ">="}


@dataclass
class Z3Formula:
    constraints: list[z3.BoolRef]  # top-level assertions with conjunctions split
    variables: dict[str, z3.ExprRef]  # new name -> Z3 constant from the file
    original: dict[str, str] = field(default_factory=dict)  # new name -> name in the file

    @property
    def int_names(self) -> list[str]:
        return [n for n, v in self.variables.items() if v.sort() == z3.IntSort()]

    @property
    def bool_names(self) -> list[str]:
        return [n for n, v in self.variables.items() if v.sort() == z3.BoolSort()]


def _split(e: z3.BoolRef) -> list[z3.BoolRef]:
    if z3.is_and(e):
        return [part for child in e.children() for part in _split(child)]
    return [e]


def load_z3(smt2: str) -> Z3Formula:
    """Parse an SMT-LIB script with Z3. Raises ValueError for anything but integer and Boolean constants."""
    try:
        assertions = z3.parse_smt2_string(smt2)
    except z3.Z3Exception as exc:
        raise ValueError(f"Z3 could not parse the formula: {exc}") from exc
    constraints = [part for a in assertions for part in _split(a)]

    found: dict[int, z3.ExprRef] = {}
    seen: set[int] = set()

    def visit(e: z3.ExprRef) -> None:
        if e.get_id() in seen:
            return
        seen.add(e.get_id())
        if e.decl().kind() == z3.Z3_OP_UNINTERPRETED:
            if e.num_args() > 0:
                raise ValueError(f"uninterpreted function {e.decl().name()} is not supported")
            if e.sort() not in (z3.IntSort(), z3.BoolSort()):
                raise ValueError(f"variable {e} has unsupported sort {e.sort()}")
            found.setdefault(e.get_id(), e)
        for child in e.children():
            visit(child)

    for c in constraints:
        visit(c)
    variables, original, counts = {}, {}, {"x": 0, "b": 0}
    for const in found.values():
        prefix = "x" if const.sort() == z3.IntSort() else "b"
        counts[prefix] += 1
        name = f"{prefix}{counts[prefix]}"
        variables[name] = const
        original[name] = const.decl().name()
    return Z3Formula(constraints, variables, original)


class _Renderer:
    def __init__(self, names: Mapping[int, str], max_chars: int):
        self.names, self.max_chars, self.memo = names, max_chars, {}
        self.uses_division = False

    def render(self, e: z3.ExprRef) -> tuple[str, int]:
        key = e.get_id()
        if key not in self.memo:
            text, prec = self._render(e)
            if len(text) > self.max_chars:
                raise ValueError(f"rendered formula exceeds {self.max_chars} characters")
            self.memo[key] = (text, prec)
        return self.memo[key]

    def wrap(self, e: z3.ExprRef, parens: bool | int) -> str:
        """Render e, in parentheses when `parens` is True, or when its precedence is below `parens` (an int)."""
        text, prec = self.render(e)
        need = parens if isinstance(parens, bool) else prec < parens
        return f"({text})" if need else text

    def _render(self, e: z3.ExprRef) -> tuple[str, int]:
        if z3.is_int_value(e):
            v = e.as_long()
            return str(v), (_ATOM if v >= 0 else _NEG)
        if z3.is_true(e) or z3.is_false(e):
            return ("true" if z3.is_true(e) else "false"), _ATOM
        kind, args = e.decl().kind(), e.children()
        if kind == z3.Z3_OP_UNINTERPRETED:
            return self.names[e.get_id()], _ATOM
        if kind == z3.Z3_OP_ADD:
            text = self.wrap(args[0], _ADD)
            for a in args[1:]:
                if z3.is_int_value(a) and a.as_long() < 0:
                    text += f" - {-a.as_long()}"
                elif a.decl().kind() == z3.Z3_OP_UMINUS:
                    text += " - " + self.wrap(a.arg(0), self.render(a.arg(0))[1] <= _ADD)
                else:
                    child, prec = self.render(a)
                    text += " + " + (f"({child})" if prec < _ADD or child.startswith("-") else child)
            return text, _ADD
        if kind == z3.Z3_OP_SUB:
            text = self.wrap(args[0], _ADD)
            for a in args[1:]:
                child, prec = self.render(a)
                text += " - " + (f"({child})" if prec <= _ADD or child.startswith("-") else child)
            return text, _ADD
        if kind == z3.Z3_OP_MUL:
            factors, i = [], 0
            while i < len(args):
                j = i
                while j + 1 < len(args) and args[j + 1].eq(args[i]) and z3.is_const(args[i]) and not z3.is_int_value(args[i]):
                    j += 1
                power = j - i + 1
                if power > 1:
                    factors.append(f"{self.names[args[i].get_id()]}^{power}")
                else:
                    child, prec = self.render(args[i])
                    factors.append(f"({child})" if prec < _MUL or (factors and child.startswith("-")) else child)
                i = j + 1
            if factors[0] == "-1" and len(factors) > 1:
                return "-" + "*".join(factors[1:]), _NEG
            return "*".join(factors), (_NEG if factors[0].startswith("-") else _MUL)
        if kind == z3.Z3_OP_UMINUS:
            return "-" + self.wrap(args[0], _NEG), _NEG
        if kind in (z3.Z3_OP_IDIV, z3.Z3_OP_MOD):
            self.uses_division = True
            name = "div" if kind == z3.Z3_OP_IDIV else "mod"
            return f"{name}({self.render(args[0])[0]}, {self.render(args[1])[0]})", _ATOM
        if kind == z3.Z3_OP_ITE:
            c, a, b = (self.render(x)[0] for x in args)
            return f"(if {c} then {a} else {b})", _ATOM
        if kind in _COMPARISONS or kind == z3.Z3_OP_EQ or (kind == z3.Z3_OP_DISTINCT and len(args) == 2):
            op = _COMPARISONS.get(kind, "=" if kind == z3.Z3_OP_EQ else "!=")
            return f"{self.wrap(args[0], _CMP + 1)} {op} {self.wrap(args[1], _CMP + 1)}", _CMP
        if kind == z3.Z3_OP_DISTINCT:
            return "distinct(" + ", ".join(self.render(a)[0] for a in args) + ")", _ATOM
        if kind == z3.Z3_OP_NOT:
            return "not " + self.wrap(args[0], True if self.render(args[0])[1] < _ATOM else False), _NOT
        if kind == z3.Z3_OP_AND:
            return " and ".join(self.wrap(a, _AND) for a in args), _AND
        if kind == z3.Z3_OP_OR:
            return " or ".join(self.wrap(a, _OR) for a in args), _OR
        if kind == z3.Z3_OP_IMPLIES:
            return f"{self.wrap(args[0], _OR)} implies {self.wrap(args[1], _OR)}", _IMPLIES
        raise ValueError(f"operator {e.decl().name()} is not supported")


def render_z3(f: Z3Formula, max_chars: int = MAX_RENDERED_CHARS) -> tuple[list[str], bool]:
    """The constraints as infix strings, and whether div/mod appear. Raises ValueError if too long."""
    renderer = _Renderer({v.get_id(): name for name, v in f.variables.items()}, max_chars)
    lines, total = [], 0
    for c in f.constraints:
        text = renderer.render(c)[0]
        total += len(text)
        if total > max_chars:
            raise ValueError(f"rendered formula exceeds {max_chars} characters")
        lines.append(text)
    return lines, renderer.uses_division


def render_z3_document(f: Z3Formula, title: str | None = None, max_chars: int = MAX_RENDERED_CHARS) -> str:
    """Like readable.render_document: header comments plus numbered constraints."""
    lines, division = render_z3(f, max_chars)
    header = [f"# {title}"] if title else []
    kinds = [f"{', '.join(f.int_names)} (integers)"] if f.int_names else []
    kinds += [f"{', '.join(f.bool_names)} (Booleans)"] if f.bool_names else []
    header += [f"# Variables: {'; '.join(kinds)}", "# Every numbered constraint must hold."]
    if division:
        header.append(f"# {DIVISION_NOTE}")
    return "\n".join(header + [""] + [f"{i}. {line}" for i, line in enumerate(lines, start=1)]) + "\n"


def failed_constraints_z3(f: Z3Formula, values: Mapping[str, int | bool]) -> list[int]:
    """Numbers (1-based) of the constraints that do not simplify to true under `values` (new names)."""
    missing = sorted(set(f.variables) - set(values))
    if missing:
        raise ValueError(f"no value for {', '.join(missing)}")
    substitution = [
        (const, z3.BoolVal(bool(values[name])) if const.sort() == z3.BoolSort() else z3.IntVal(int(values[name])))
        for name, const in f.variables.items()
    ]
    return [i for i, c in enumerate(f.constraints, start=1)
            if not z3.is_true(z3.simplify(z3.substitute(c, *substitution)))]
