"""Formula AST for quantifier-free non-linear integer arithmetic.

A formula is a conjunction of clauses; a clause is a disjunction of literals;
a literal is a possibly negated atom comparing two integer terms.

Integer division and modulo follow SMT-LIB (Euclidean) semantics: the
remainder is always in [0, |b|). Divisors are always non-zero constants.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Mapping, Union

Assignment = Mapping[str, int]


def euclid_mod(a: int, b: int) -> int:
    """SMT-LIB `mod`: the remainder in [0, |b|)."""
    return a % abs(b)


def euclid_div(a: int, b: int) -> int:
    """SMT-LIB `div`: the quotient q with a = b*q + euclid_mod(a, b)."""
    return (a - euclid_mod(a, b)) // b


# ---------------------------------------------------------------- terms


@dataclass(frozen=True)
class Var:
    name: str

    def evaluate(self, sigma: Assignment) -> int:
        return sigma[self.name]

    def degree(self) -> int:
        return 1

    def smt2(self) -> str:
        return self.name

    def infix(self) -> str:
        return self.name

    def python(self) -> str:
        return self.name


@dataclass(frozen=True)
class Const:
    value: int

    def evaluate(self, sigma: Assignment) -> int:
        return self.value

    def degree(self) -> int:
        return 0

    def smt2(self) -> str:
        return str(self.value) if self.value >= 0 else f"(- {-self.value})"

    def infix(self) -> str:
        return str(self.value) if self.value >= 0 else f"({self.value})"

    def python(self) -> str:
        return f"({self.value})"


ARITH_OPS = ("+", "-", "*", "div", "mod")
_INFIX_SYMBOL = {"+": "+", "-": "-", "*": "*"}


@dataclass(frozen=True)
class BinOp:
    op: str
    left: "Term"
    right: "Term"

    def __post_init__(self) -> None:
        if self.op not in ARITH_OPS:
            raise ValueError(f"unknown arithmetic operator: {self.op}")
        if self.op in ("div", "mod"):
            if not isinstance(self.right, Const) or self.right.value == 0:
                raise ValueError("div/mod require a non-zero constant divisor")

    def evaluate(self, sigma: Assignment) -> int:
        a, b = self.left.evaluate(sigma), self.right.evaluate(sigma)
        if self.op == "+":
            return a + b
        if self.op == "-":
            return a - b
        if self.op == "*":
            return a * b
        if self.op == "div":
            return euclid_div(a, b)
        return euclid_mod(a, b)

    def degree(self) -> int:
        if self.op == "*":
            return self.left.degree() + self.right.degree()
        if self.op in ("div", "mod"):
            return self.left.degree()
        return max(self.left.degree(), self.right.degree())

    def smt2(self) -> str:
        return f"({self.op} {self.left.smt2()} {self.right.smt2()})"

    def infix(self) -> str:
        if self.op in ("div", "mod"):
            return f"{self.op}({self.left.infix()}, {self.right.infix()})"
        return f"({self.left.infix()} {_INFIX_SYMBOL[self.op]} {self.right.infix()})"

    def python(self) -> str:
        if self.op in ("div", "mod"):
            return f"_{self.op}({self.left.python()}, {self.right.python()})"
        return f"({self.left.python()} {self.op} {self.right.python()})"


Term = Union[Var, Const, BinOp]

# ---------------------------------------------------------------- atoms and Boolean structure

RELATIONS = ("=", "!=", "<", "<=")
_SMT2_RELATION = {"=": "=", "!=": "distinct", "<": "<", "<=": "<="}
_INFIX_RELATION = {"=": "=", "!=": "≠", "<": "<", "<=": "≤"}
_PY_RELATION = {"=": "==", "!=": "!=", "<": "<", "<=": "<="}


@dataclass(frozen=True)
class Atom:
    relation: str
    lhs: Term
    rhs: Term

    def __post_init__(self) -> None:
        if self.relation not in RELATIONS:
            raise ValueError(f"unknown relation: {self.relation}")

    def evaluate(self, sigma: Assignment) -> bool:
        a, b = self.lhs.evaluate(sigma), self.rhs.evaluate(sigma)
        if self.relation == "=":
            return a == b
        if self.relation == "!=":
            return a != b
        if self.relation == "<":
            return a < b
        return a <= b

    def degree(self) -> int:
        return max(self.lhs.degree(), self.rhs.degree())

    def smt2(self) -> str:
        return f"({_SMT2_RELATION[self.relation]} {self.lhs.smt2()} {self.rhs.smt2()})"

    def infix(self) -> str:
        return f"{self.lhs.infix()} {_INFIX_RELATION[self.relation]} {self.rhs.infix()}"

    def python(self) -> str:
        return f"({self.lhs.python()} {_PY_RELATION[self.relation]} {self.rhs.python()})"


@dataclass(frozen=True)
class Literal:
    atom: Atom
    negated: bool = False

    def evaluate(self, sigma: Assignment) -> bool:
        return self.atom.evaluate(sigma) != self.negated

    def smt2(self) -> str:
        return f"(not {self.atom.smt2()})" if self.negated else self.atom.smt2()

    def infix(self) -> str:
        return f"¬({self.atom.infix()})" if self.negated else self.atom.infix()

    def python(self) -> str:
        return f"(not {self.atom.python()})" if self.negated else self.atom.python()


@dataclass(frozen=True)
class Clause:
    literals: tuple[Literal, ...]

    def __post_init__(self) -> None:
        if not self.literals:
            raise ValueError("a clause needs at least one literal")

    def evaluate(self, sigma: Assignment) -> bool:
        return any(lit.evaluate(sigma) for lit in self.literals)

    def degree(self) -> int:
        return max(lit.atom.degree() for lit in self.literals)

    def smt2(self) -> str:
        if len(self.literals) == 1:
            return self.literals[0].smt2()
        return "(or " + " ".join(lit.smt2() for lit in self.literals) + ")"

    def infix(self) -> str:
        return " ∨ ".join(lit.infix() for lit in self.literals)

    def python(self) -> str:
        return "(" + " or ".join(lit.python() for lit in self.literals) + ")"


@dataclass(frozen=True)
class Formula:
    variables: tuple[str, ...]
    clauses: tuple[Clause, ...]

    def __post_init__(self) -> None:
        if not self.clauses:
            raise ValueError("a formula needs at least one clause")

    def evaluate(self, sigma: Assignment) -> bool:
        return all(clause.evaluate(sigma) for clause in self.clauses)

    def degree(self) -> int:
        return max(clause.degree() for clause in self.clauses)

    def infix_clauses(self) -> list[str]:
        return [clause.infix() for clause in self.clauses]

    def compile(self) -> Callable[..., bool]:
        """Compile to a fast Python predicate taking the variables positionally."""
        source = " and ".join(clause.python() for clause in self.clauses)
        params = ", ".join(self.variables)
        namespace = {"_div": euclid_div, "_mod": euclid_mod}
        return eval(f"lambda {params}: {source}", namespace)  # noqa: S307 - source is generated by us
