"""Bounded enumeration: search for any solution with |x_i| <= bound.

Used to stratify benchmarks (enumeration-easy vs -hard) and as the
brute-force baseline.
"""

from __future__ import annotations

import itertools
from dataclasses import asdict, dataclass

from .formula import Formula


@dataclass
class EnumerationResult:
    bound: int
    points_checked: int
    complete: bool  # True if the whole box was searched (or a solution was found)
    solution: dict[str, int] | None

    @property
    def stratum(self) -> str:
        if self.solution is not None:
            return "enumeration-easy"
        return "enumeration-hard" if self.complete else "unlabeled"

    def to_dict(self) -> dict:
        return {**asdict(self), "stratum": self.stratum}


def enumerate_box(formula: Formula, bound: int, max_points: int) -> EnumerationResult:
    """Search the box [-bound, bound]^n, smallest magnitudes first.

    Skips the search (complete=False) if the box has more than max_points points.
    """
    n = len(formula.variables)
    if (2 * bound + 1) ** n > max_points:
        return EnumerationResult(bound, 0, complete=False, solution=None)

    predicate = formula.compile()
    values = sorted(range(-bound, bound + 1), key=abs)
    checked = 0
    for point in itertools.product(values, repeat=n):
        checked += 1
        if predicate(*point):
            return EnumerationResult(bound, checked, True, dict(zip(formula.variables, point)))
    return EnumerationResult(bound, checked, True, None)
