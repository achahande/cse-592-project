import random

import pytest

from niabench.config import GenConfig, preset
from niabench.formula import Atom, BinOp, Clause, Const, Formula, Literal, Var
from niabench.generator import generate
from niabench.readable import render_document, render_term
from niabench.sampling import sample_assignment, sample_term
from niabench.simplify import simplify_formula, simplify_term
from niabench.smtlib import from_smtlib, to_smtlib

x, y, z = Var("x"), Var("y"), Var("z")


def mul(a, b):
    return BinOp("*", a, b)


def add(a, b):
    return BinOp("+", a, b)


def sub(a, b):
    return BinOp("-", a, b)


# ---------------------------------------------------------------- simplification


@pytest.mark.parametrize("seed", range(300))
def test_simplify_preserves_value(seed):
    cfg = GenConfig(max_depth=5)
    rng = random.Random(seed)
    term = sample_term(cfg, rng, ("x1", "x2", "x3"), cfg.max_depth)
    simple = simplify_term(term)
    for _ in range(5):
        sigma = sample_assignment(cfg, rng)
        assert simple.evaluate(sigma) == term.evaluate(sigma)


@pytest.mark.parametrize("term, expected", [
    (mul(Const(8), Const(5)), Const(40)),
    (add(x, Const(0)), x),
    (mul(Const(1), x), x),
    (mul(x, Const(0)), Const(0)),
    (add(Const(5), x), add(x, Const(5))),
    (add(x, Const(-5)), sub(x, Const(5))),
    (mul(x, Const(3)), mul(Const(3), x)),
    (mul(Const(2), mul(Const(3), x)), mul(Const(6), x)),
    (BinOp("mod", x, Const(-1)), Const(0)),
])
def test_simplify_rules(term, expected):
    assert simplify_term(term) == expected


def test_simplify_keeps_factored_products():
    term = mul(sub(x, y), add(y, z))
    assert simplify_term(term) == term


# ---------------------------------------------------------------- rendering


@pytest.mark.parametrize("term, expected", [
    (mul(x, x), "x^2"),
    (mul(mul(Const(-3), x), mul(y, x)), "-3*x^2*y"),
    (mul(Const(-1), x), "-x"),
    (sub(x, sub(y, z)), "x - (y - z)"),
    (add(x, sub(y, z)), "x + y - z"),
    (mul(sub(x, y), add(y, z)), "(x - y)*(y + z)"),
    (mul(x, Const(-3)), "-3*x"),
    (mul(sub(x, y), Const(-3)), "(x - y)*(-3)"),
    (sub(x, Const(-3)), "x - (-3)"),
    (BinOp("mod", mul(Const(4), x), Const(-10)), "mod(4*x, -10)"),
])
def test_render_term(term, expected):
    assert render_term(term) == expected


def test_render_pilot_instance():
    # (x - z*(y - z)) * (x - 3y - z - 5) = -377
    lhs = mul(sub(x, mul(z, sub(y, z))), sub(sub(sub(x, mul(Const(3), y)), z), Const(5)))
    formula = Formula(("x", "y", "z"), (Clause((Literal(Atom("=", lhs, Const(-377))),)),))
    assert "1. (x - z*(y - z))*(x - 3*y - z - 5) = -377" in render_document(formula)


# ---------------------------------------------------------------- SMT-LIB round trip


@pytest.mark.parametrize("seed", range(30))
def test_smtlib_round_trip(seed):
    cfg = GenConfig(num_vars=4, num_clauses=4, max_clause_width=3, max_depth=4, max_degree=4)
    formula, _ = generate(cfg, random.Random(seed))
    assert from_smtlib(to_smtlib(formula, status="sat")) == formula


def test_parse_general_operators():
    text = """(declare-fun a () Int)(declare-const b Int)
              (assert (and (> a 2) (>= (- a) (- 3)) (or (not (= (+ a b 1) 0)) (distinct a b))))"""
    formula = from_smtlib(text)
    assert formula.variables == ("a", "b")
    assert len(formula.clauses) == 3
    assert formula.evaluate({"a": 3, "b": 0})
    assert not formula.evaluate({"a": 4, "b": 0})


def test_generated_formulas_are_already_simplified():
    for seed in range(30):
        formula, _ = generate(preset("unbounded"), random.Random(seed))
        assert simplify_formula(formula) == formula
