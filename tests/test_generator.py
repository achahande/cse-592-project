import random

import pytest
import z3

from niabench.config import GenConfig, preset
from niabench.generator import generate
from niabench.sampling import sample_assignment
from niabench.smtlib import to_smtlib

CONFIGS = [
    preset("bounded"),
    preset("unbounded"),
    GenConfig(num_vars=4, num_clauses=5, max_clause_width=3, max_depth=4, max_degree=4),
]


def _z3_holds(smt2: str, sigma: dict[str, int]) -> bool:
    assertions = z3.parse_smt2_string(smt2)
    subst = [(z3.Int(name), z3.IntVal(value)) for name, value in sigma.items()]
    return all(z3.is_true(z3.simplify(z3.substitute(a, *subst))) for a in assertions)


@pytest.mark.parametrize("cfg", CONFIGS)
@pytest.mark.parametrize("seed", range(25))
def test_planted_model_satisfies_formula(cfg, seed):
    formula, sigma = generate(cfg, random.Random(seed))
    assert formula.evaluate(sigma)
    assert formula.compile()(*(sigma[v] for v in formula.variables))
    # Independent check: Z3 parses the SMT-LIB output and agrees σ satisfies it.
    assert _z3_holds(to_smtlib(formula), sigma)


@pytest.mark.parametrize("seed", range(25))
def test_degree_bounds_respected(seed):
    cfg = CONFIGS[2]
    formula, _ = generate(cfg, random.Random(seed))
    assert formula.degree() <= cfg.max_degree


def test_generation_is_deterministic():
    cfg = preset("bounded")
    a = generate(cfg, random.Random("7-3"))
    b = generate(cfg, random.Random("7-3"))
    assert a == b


def test_bounded_assignment_respects_bound():
    cfg = preset("bounded")
    rng = random.Random(0)
    for _ in range(200):
        assert all(abs(v) <= 1000 for v in sample_assignment(cfg, rng).values())
