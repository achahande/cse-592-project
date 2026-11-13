import json

from niabench.config import GenConfig
from niabench.enumeration import enumerate_box
from niabench.formula import Atom, BinOp, Clause, Const, Formula, Literal, Var
from niabench.pipeline import PipelineConfig, run
from niabench.solver import SolverConfig, run_z3, verdict
from niabench.storage import FORMULA_FILE, META_FILE, folder_name, next_id, parse_id

EASY_SMT2 = "(declare-const x Int)(assert (= (* x x) 49))(check-sat)"


def _square_formula(target: int) -> Formula:
    atom = Atom("=", BinOp("*", Var("x1"), Var("x1")), Const(target))
    return Formula(("x1",), (Clause((Literal(atom),)),))


def test_run_z3_sat_with_model():
    runs = run_z3(EASY_SMT2, SolverConfig(timeout_s=5, seeds=(0,)))
    assert len(runs) == 2  # two strategies × one seed
    assert verdict(runs) == "sat"
    assert all(r.model["x"] ** 2 == 49 for r in runs if r.result == "sat")


def test_model_ignores_internal_div_functions():
    # Z3's model here also interprets div0/mod0 (division by a variable); only x and y are the answer.
    smt2 = "(declare-const x Int)(declare-const y Int)(assert (= (div x y) 2))(assert (= (* x y) 50))"
    runs = run_z3(smt2, SolverConfig(timeout_s=5, seeds=(0,), strategies=("default",)))
    assert runs[0].result == "sat", runs[0]
    assert set(runs[0].model) == {"x", "y"}


def test_verdict_never_counts_errors_as_unknown():
    from niabench.solver import RunResult

    unknown, error = RunResult("default", 0, "unknown"), RunResult("default", 1, "error")
    assert verdict([unknown, unknown]) == "unknown"
    assert verdict([unknown, error]) == "error"
    assert verdict([error, RunResult("qfnia", 0, "sat")]) == "sat"


def test_enumeration_strata():
    assert enumerate_box(_square_formula(49), 20, 10_000).stratum == "enumeration-easy"
    assert enumerate_box(_square_formula(48), 20, 10_000).stratum == "enumeration-hard"
    assert enumerate_box(_square_formula(49), 20, 10).stratum == "unlabeled"


def test_pipeline_writes_benchmark_folders(tmp_path):
    cfg = PipelineConfig(
        gen=GenConfig(num_vars=2, num_clauses=1, max_depth=2, max_degree=2),
        solver=SolverConfig(timeout_s=2, seeds=(0,)),
        solved_fraction=1.0,
    )
    stats = run(tmp_path, count=2, cfg=cfg, seed=1, log=lambda _: None)
    assert stats.kept == 2
    folders = sorted(p for p in tmp_path.iterdir())
    assert [parse_id(f.name) for f in folders] == [1, 2]
    for folder in folders:
        assert (folder / FORMULA_FILE).read_text().startswith("(set-logic QF_NIA)")
        meta = json.loads((folder / META_FILE).read_text())
        assert meta["ground_truth"] == "sat"
        assert meta["z3_verdict"] == meta["z3"]["verdict"]
        assert meta["z3_timeout_s"] == 2
        assert set(meta["planted_model"]) == {"x1", "x2"}
        assert meta["z3"]["verdict"] in {"sat", "unknown"}  # never unsat: σ is planted
        assert folder.name.endswith("-unknown") == (meta["z3_verdict"] == "unknown")


def test_folder_tags_and_next_id(tmp_path):
    assert folder_name(7) == "000007"
    assert folder_name(7, "unknown") == "000007-unknown"
    assert parse_id("000007-unknown") == 7 and parse_id("README.md") is None
    (tmp_path / "000001").mkdir()
    (tmp_path / "000004-unknown").mkdir()
    assert next_id(tmp_path) == 5


def test_recheck_updates_verdict_and_tag(tmp_path):
    from niabench.pipeline import recheck

    cfg = PipelineConfig(gen=GenConfig(num_vars=2, num_clauses=1, max_depth=2, max_degree=2),
                         solver=SolverConfig(timeout_s=5, seeds=(0,)), solved_fraction=1.0)
    run(tmp_path, count=1, cfg=cfg, seed=1, log=lambda _: None)
    folder = next(tmp_path.iterdir())
    meta = json.loads((folder / META_FILE).read_text())
    assert meta["z3_verdict"] == "sat"
    # Pretend it had been recorded as unknown, then re-check.
    meta["z3_verdict"] = "unknown"
    (folder / META_FILE).write_text(json.dumps(meta))
    tagged = folder.rename(folder.with_name(folder.name + "-unknown"))
    old, new, target = recheck(tagged)
    assert (old, new, target.name) == ("unknown", "sat", folder.name)
    assert json.loads((target / META_FILE).read_text())["z3_verdict"] == "sat"


def test_recheck_never_checked_benchmark(tmp_path):
    import pytest

    from niabench.pipeline import recheck
    from niabench.storage import write_benchmark

    folder = write_benchmark(tmp_path, 1, EASY_SMT2, None, {"id": "000001", "ground_truth": "sat"})
    with pytest.raises(ValueError):
        recheck(folder)
    old, new, target = recheck(folder, SolverConfig(timeout_s=5, seeds=(0,)))
    assert (old, new, target) == (None, "sat", folder)
    meta = json.loads((folder / META_FILE).read_text(encoding="utf-8"))
    assert meta["z3_verdict"] == "sat" and len(meta["z3"]["runs"]) == 2


def test_model_includes_boolean_variables():
    smt2 = "(declare-const x Int)(declare-const p Bool)(assert (and p (= (* x x) 9)))"
    runs = run_z3(smt2, SolverConfig(timeout_s=5, seeds=(0,), strategies=("default",)))
    assert runs[0].result == "sat", runs[0]
    assert runs[0].model["p"] is True and runs[0].model["x"] ** 2 == 9
