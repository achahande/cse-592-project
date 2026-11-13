import json
import random

import pytest

from niabench.config import GenConfig
from niabench.enumeration import enumerate_box
from niabench.fast_enumeration import baseline_folder, enumerate_fast, evaluate_array
from niabench.formula import Atom, BinOp, Clause, Const, Formula, Literal, Var
from niabench.generator import generate
from niabench.smtlib import to_smtlib
from niabench.storage import META_FILE, write_benchmark

np = pytest.importorskip("numpy")


def _equation(lhs, k, variables):
    return Formula(variables, (Clause((Literal(Atom("=", lhs, Const(k))),)),))


def _cubes(k):
    cube = lambda v: BinOp("*", BinOp("*", Var(v), Var(v)), Var(v))  # noqa: E731
    return _equation(BinOp("+", BinOp("+", cube("x"), cube("y")), cube("z")), k, ("x", "y", "z"))


@pytest.mark.parametrize("n", [1, 2, 3])
@pytest.mark.parametrize("seed", range(20))
def test_agrees_with_slow_enumeration(n, seed):
    cfg = GenConfig(num_vars=n, num_clauses=2, max_clause_width=2, magnitude_exp=1.2, min_degree=1)
    formula, _ = generate(cfg, random.Random(seed))
    slow = enumerate_box(formula, 6, 10**6)
    fast = enumerate_fast(formula, 6)
    assert fast.complete
    assert (fast.solution is None) == (slow.solution is None)
    if fast.solution is not None:
        assert formula.evaluate(fast.solution) and max(map(abs, fast.solution.values())) <= 6


@pytest.mark.parametrize("seed", range(10))
def test_vectorized_evaluation_matches_python(seed):
    formula, _ = generate(GenConfig(num_vars=2, num_clauses=3, max_clause_width=3), random.Random(seed))
    values = np.arange(-9, 10, dtype=np.int64)
    x1, x2 = np.meshgrid(values, values, indexing="ij")
    got = evaluate_array(formula, {"x1": x1, "x2": x2})
    want = [[formula.evaluate({"x1": int(a), "x2": int(b)}) for b in values] for a in values]
    assert np.array_equal(got, np.array(want))


def test_finds_sum_of_three_cubes_and_searches_each_point_once():
    r = enumerate_fast(_cubes(3), 10)
    assert sum(v ** 3 for v in r.solution.values()) == 3
    none = enumerate_fast(_cubes(4), 10)  # 4 is 4 mod 9: no solutions at all
    assert none.solution is None and none.complete and none.points_checked == 21 ** 3


def test_point_limit_and_overflow():
    r = enumerate_fast(_cubes(4), 1000, max_points=50_000)
    assert not r.complete and r.solution is None and r.points_checked >= 50_000
    with pytest.raises(OverflowError):
        enumerate_fast(_cubes(4), 2_000_000)


def test_single_variable():
    square = _equation(BinOp("*", Var("x"), Var("x")), 49, ("x",))
    assert abs(enumerate_fast(square, 10).solution["x"]) == 7


def test_baseline_folder(tmp_path):
    folder = write_benchmark(tmp_path, 1, to_smtlib(_cubes(29)), None, {"id": "000001"})
    record = baseline_folder(folder, 10)
    stored = json.loads((folder / META_FILE).read_text(encoding="utf-8"))["enumeration_baseline"]
    assert stored == record and sum(v ** 3 for v in record["solution"].values()) == 29
    bad = write_benchmark(tmp_path, 2, "(declare-fun x () Int)(assert (let ((a x)) (= a 1)))", None, {"id": "000002"})
    assert "error" in baseline_folder(bad, 10)


def test_many_variables_stop_instead_of_running_out_of_memory():
    names = tuple(f"x{i}" for i in range(1, 27))
    lhs = Var("x1")
    for name in names[1:]:
        lhs = BinOp("+", lhs, BinOp("*", Var(name), Var(name)))
    r = enumerate_fast(_equation(lhs, 10**6, names), 100)
    assert not r.complete and r.solution is None and r.bound < 100


def test_more_variables_than_numpy_dimensions():
    names = tuple(f"x{i}" for i in range(1, 81))
    lhs = Var("x1")
    for name in names[1:]:
        lhs = BinOp("+", lhs, Var(name))
    r = enumerate_fast(_equation(lhs, 5, names), 10)
    assert (r.complete, r.solution, r.bound, r.points_checked) == (False, None, -1, 0)
