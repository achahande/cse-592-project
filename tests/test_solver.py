import pytest

from niabench.solver import SolverConfig, run_z3, verdict

SAT = "(declare-fun x () Int)\n(declare-fun y () Int)\n(assert (= (* x y) 6))\n(assert (> x y 0))\n"
UNSAT = "(declare-fun x () Int)\n(assert (= (* x x) 2))\n"


@pytest.mark.parametrize("max_parallel", [None, 1, 2])
def test_all_runs_complete_in_order_under_any_parallelism(max_parallel):
    cfg = SolverConfig(timeout_s=10, seeds=(0, 1, 2))
    results = run_z3(SAT, cfg, max_parallel=max_parallel)
    assert [(r.strategy, r.seed) for r in results] == [(s, seed) for s in cfg.strategies for seed in cfg.seeds]
    assert all(r.result == "sat" for r in results)
    assert all(r.model["x"] * r.model["y"] == 6 and r.model["x"] > r.model["y"] > 0 for r in results)
    assert verdict(results) == "sat"


def test_unsat():
    results = run_z3(UNSAT, SolverConfig(timeout_s=10, seeds=(0,)), max_parallel=1)
    assert verdict(results) == "unsat"


def test_parse_error_is_reported_not_hung():
    results = run_z3("(assert (= x 1))", SolverConfig(timeout_s=10, seeds=(0,)), max_parallel=1)
    assert {r.result for r in results} == {"error"}
    assert verdict(results) == "error"


def test_max_parallel_must_be_positive():
    with pytest.raises(ValueError):
        run_z3(SAT, SolverConfig(seeds=(0,)), max_parallel=0)


def test_cvc5_sat_with_model_and_unsat():
    cfg = SolverConfig(timeout_s=10, seeds=(0, 1), strategies=("cvc5",))
    results = run_z3(SAT, cfg, max_parallel=2)
    assert [(r.strategy, r.seed) for r in results] == [("cvc5", 0), ("cvc5", 1)]
    assert all(r.result == "sat" and r.model["x"] * r.model["y"] == 6 and r.model["x"] > r.model["y"] > 0
               for r in results)
    assert verdict(run_z3(UNSAT, SolverConfig(timeout_s=10, seeds=(0,), strategies=("cvc5",)))) == "unsat"


def test_cvc5_parse_error_is_reported():
    results = run_z3("(assert (= x 1))", SolverConfig(timeout_s=10, seeds=(0,), strategies=("cvc5",)))
    assert verdict(results) == "error"


def test_unknown_strategy_rejected():
    with pytest.raises(ValueError):
        SolverConfig(strategies=("yices",))
