import csv

import pytest

from niabench.screen import read_screen, screen_instances
from niabench.smtcomp import SOLVED_SAT, IndexRow
from niabench.smtcomp_import import Subset, select
from niabench.solver import RunResult

SAT = "(declare-const x Int)(assert (= (* x x) 49))(check-sat)"
UNSAT = "(declare-const x Int)(assert (= (* x x) 2))(check-sat)"


def _fake_run(calls):
    def run(smt2, cfg):
        calls.append(smt2)
        return [RunResult(cfg.strategies[0], cfg.seeds[0], "unknown" if "unknown" in smt2 else "sat", 0.5)]
    return run


def test_screen_writes_csv_and_resumes(tmp_path):
    out = tmp_path / "screen.csv"
    calls = []
    texts = {"f/a.smt2": "sat", "f/b.smt2": "unknown"}
    assert screen_instances(texts, out, workers=2, run=_fake_run(calls), log=lambda _: None) == \
        {"f/a.smt2": "sat", "f/b.smt2": "unknown"}
    assert len(calls) == 2
    texts["f/c.smt2"] = "unknown again"
    screen_instances(texts, out, workers=2, run=_fake_run(calls), log=lambda _: None)
    assert len(calls) == 3  # only the new instance ran
    with out.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert [r["path"] for r in rows].count("f/a.smt2") == 1 and rows[0]["timeout_s"] == "10.0"
    assert read_screen(tmp_path / "missing.csv") == {}


def test_screen_with_z3(tmp_path):
    results = screen_instances({"sat.smt2": SAT, "unsat.smt2": UNSAT}, tmp_path / "s.csv", timeout_s=5,
                               workers=2, log=lambda _: None)
    assert results == {"sat.smt2": "sat", "unsat.smt2": "unsat"}


def _row(path):
    return IndexRow(path=path, family="vm", status="sat", asserts=1, bytes=10, years_run="2025",
                    attempts=1, solves=1, best_solve_s=1.0, tier=SOLVED_SAT)


def test_select_by_screen_result():
    subset = Subset("t", "test", tiers=(SOLVED_SAT,), families=("vm",), screened="unknown")
    rows = [_row("vm/a.smt2"), _row("vm/b.smt2"), _row("vm/c.smt2")]
    with pytest.raises(ValueError):
        select(rows, subset)
    screen = {"vm/a.smt2": "unknown", "vm/b.smt2": "sat"}
    assert [r.path for r in select(rows, subset, screen=screen)] == ["vm/a.smt2"]
