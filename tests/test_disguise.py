import itertools
import json
import random

import pytest

from niabench.config import GenConfig
from niabench.disguise import disguise, disguise_folder, expand, load_disguise, polynomial_term, random_unimodular
from niabench.formula import Atom, BinOp, Clause, Const, Formula, Literal, Var
from niabench.generator import generate
from niabench.readable import render_document
from niabench.smtlib import from_smtlib, to_smtlib
from niabench.storage import FORMULA_FILE, META_FILE, READABLE_FILE, write_benchmark

NO_DIVISION = (("*", 3.0), ("+", 2.0), ("-", 2.0), ("scale", 1.0))
CONFIG = GenConfig(num_vars=3, num_clauses=4, max_clause_width=2, magnitude_exp=3.0, op_weights=NO_DIVISION)


def _cubes(k: int) -> Formula:
    cube = lambda v: BinOp("*", BinOp("*", Var(v), Var(v)), Var(v))  # noqa: E731
    lhs = BinOp("+", BinOp("+", cube("x"), cube("y")), cube("z"))
    return Formula(("x", "y", "z"), (Clause((Literal(Atom("=", lhs, Const(k))),)),))


@pytest.mark.parametrize("n", range(1, 8))
@pytest.mark.parametrize("seed", range(10))
def test_matrix_inverse(n, seed):
    m, inv = random_unimodular(n, random.Random(seed))
    identity = [[int(i == j) for j in range(n)] for i in range(n)]
    assert [[sum(m[i][k] * inv[k][j] for k in range(n)) for j in range(n)] for i in range(n)] == identity
    if n >= 2:
        assert all(sum(v != 0 for v in row) >= 2 for row in m)


@pytest.mark.parametrize("seed", range(30))
def test_disguise_preserves_truth_under_the_change_of_variables(seed):
    formula, sigma = generate(CONFIG, random.Random(seed))
    disguised, change = disguise(formula, random.Random(seed))
    y = change.to_new(sigma)
    assert change.to_original(y) == sigma
    assert disguised.evaluate(y)  # the planted model, translated, solves the disguised formula
    rng = random.Random(seed)
    for _ in range(20):
        point = {v: rng.randint(-50, 50) for v in disguised.variables}
        assert disguised.evaluate(point) == formula.evaluate(change.to_original(point))


def test_disguised_cubes_hide_the_shape():
    formula = _cubes(42)
    disguised, change = disguise(formula, random.Random(0))
    text = render_document(disguised)
    assert "x1" in text and "x^3" not in text and "= 42" in text
    known = {"x": -80538738812075974, "y": 80435758145817515, "z": 12602123297335631}
    assert formula.evaluate(known)
    assert disguised.evaluate(change.to_new(known))


def test_disguised_formula_round_trips_through_smtlib():
    formula, _ = generate(CONFIG, random.Random(1))
    disguised, _ = disguise(formula, random.Random(1))
    parsed = from_smtlib(to_smtlib(disguised))
    for point in itertools.product(range(-2, 3), repeat=3):
        values = dict(zip(disguised.variables, point))
        assert parsed.evaluate(values) == disguised.evaluate(values)


def test_expand_and_polynomial_term():
    p = expand(BinOp("*", BinOp("-", Var("a"), Const(1)), BinOp("+", Var("a"), Const(1))), {"a": {("a",): 1}})
    assert p == {("a", "a"): 1, (): -1}
    assert polynomial_term(p).evaluate({"a": 5}) == 24
    with pytest.raises(ValueError):
        expand(BinOp("div", Var("a"), Const(2)), {"a": {("a",): 1}})


def test_disguise_folder(tmp_path):
    formula = _cubes(10)
    meta = {"id": "000007", "ground_truth": "sat", "source": {"path": "fam/STC_0010.smt2"}}
    source = write_benchmark(tmp_path / "math", 7, to_smtlib(formula, status="sat"), None, meta, tag="unknown")
    target = disguise_folder(source, tmp_path / "math-disguised", seed=3)
    assert target.name == "000007"
    new_meta = json.loads((target / META_FILE).read_text(encoding="utf-8"))
    assert new_meta["disguise_of"] == "math/000007" and new_meta["source"] == meta["source"]
    assert "STC" not in (target / FORMULA_FILE).read_text(encoding="utf-8")
    assert "x1" in (target / READABLE_FILE).read_text(encoding="utf-8")
    change = load_disguise(target)
    assert from_smtlib((target / FORMULA_FILE).read_text(encoding="utf-8")).evaluate(change.to_new({"x": 1, "y": 1, "z": 2}))
    assert disguise_folder(source, tmp_path / "again", seed=3).joinpath(FORMULA_FILE).read_text() == \
        (target / FORMULA_FILE).read_text()
