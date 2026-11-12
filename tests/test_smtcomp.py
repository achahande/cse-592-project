import io
import tarfile

import pytest

from niabench.smtcomp import (
    NOT_RUN,
    SOLVED_OTHER,
    SOLVED_SAT,
    UNSOLVED_SAT,
    UNSOLVED_UNKNOWN,
    UNSOLVED_UNSAT,
    archive_sizes,
    build_index,
    load_attempts,
    load_library,
    read_index,
    write_index,
)


def _file(name, family=("fam",), logic="QF_NIA", incremental=False):
    return {"incremental": incremental, "logic": logic, "family": list(family), "name": name}


def _result(name, solver, result, seconds=1.0, family=("fam",), logic="QF_NIA", track="SingleQuery"):
    return {"track": track, "solver": solver, "file": _file(name, family, logic), "result": result,
            "cpu_time": seconds, "wallclock_time": seconds, "memory_usage": 0.0}


LIBRARY = {
    "incremental": [],
    "non_incremental": [
        {"file": _file("a.smt2"), "status": "sat", "asserts": 1},
        {"file": _file("b.smt2"), "status": "unknown", "asserts": 2},
        {"file": _file("c.smt2"), "status": "unsat", "asserts": 3},
        {"file": _file("d.smt2"), "status": "sat", "asserts": 4},
        {"file": _file("e.smt2"), "status": "unknown", "asserts": 5},
        {"file": _file("f.smt2", family=("deep", "sub")), "status": "sat", "asserts": 6},
        {"file": _file("other.smt2", logic="QF_LIA"), "status": "sat", "asserts": 1},
    ],
}

RESULTS = {
    2024: {"results": [
        _result("a.smt2", "s1", "Timeout", 1200.0),
        _result("b.smt2", "s1", "unknown", 3.0),
        _result("c.smt2", "s1", "OutOfMemory", 50.0),
        _result("d.smt2", "s1", "Timeout", 1200.0),
        _result("e.smt2", "s1", "unsat", 7.5),
        _result("other.smt2", "s1", "sat", 1.0, logic="QF_LIA"),
        _result("a.smt2", "s1", "sat", 1.0, track="Incremental"),
    ]},
    2025: {"results": [
        _result("a.smt2", "s2", "unknown", 2.0),
        _result("d.smt2", "s2", "sat", 30.25),
        _result("d.smt2", "s3", "sat", 12.5),
    ]},
}


def _index():
    return build_index(load_library(LIBRARY, "QF_NIA"), load_attempts(RESULTS, "QF_NIA"))


def test_library_keeps_only_the_logic_and_uses_full_paths():
    library = load_library(LIBRARY, "QF_NIA")
    assert set(library) == {"fam/a.smt2", "fam/b.smt2", "fam/c.smt2", "fam/d.smt2", "fam/e.smt2", "deep/sub/f.smt2"}
    assert library["deep/sub/f.smt2"] == {"status": "sat", "asserts": 6}


def test_attempts_skip_other_logics_and_tracks():
    attempts = load_attempts(RESULTS, "QF_NIA")
    assert [(a.year, a.solver, a.result) for a in attempts["fam/a.smt2"]] == [(2024, "s1", "timeout"), (2025, "s2", "unknown")]
    assert "fam/other.smt2" not in attempts


def test_tiers():
    tiers = {r.path: r.tier for r in _index()}
    assert tiers == {
        "fam/a.smt2": UNSOLVED_SAT,
        "fam/b.smt2": UNSOLVED_UNKNOWN,
        "fam/c.smt2": UNSOLVED_UNSAT,
        "fam/d.smt2": SOLVED_SAT,
        "fam/e.smt2": SOLVED_OTHER,
        "deep/sub/f.smt2": NOT_RUN,
    }


def test_row_statistics():
    rows = {r.path: r for r in _index()}
    d = rows["fam/d.smt2"]
    assert (d.years_run, d.attempts, d.solves, d.best_solve_s) == ("2024;2025", 3, 2, 12.5)
    a = rows["fam/a.smt2"]
    assert (a.attempts, a.solves, a.best_solve_s) == (2, 0, None)
    assert rows["deep/sub/f.smt2"].family == "deep"


def test_index_round_trip(tmp_path):
    rows = _index()
    write_index(rows, tmp_path / "index.csv")
    assert read_index(tmp_path / "index.csv") == rows


def test_archive_sizes(tmp_path):
    zstandard = pytest.importorskip("zstandard")
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w") as tar:
        for name, data in [("non-incremental/QF_NIA/fam/a.smt2", b"(check-sat)"),
                           ("non-incremental/QF_LIA/fam/x.smt2", b"ignored")]:
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    archive = tmp_path / "QF_NIA.tar.zst"
    archive.write_bytes(zstandard.ZstdCompressor().compress(raw.getvalue()))
    assert archive_sizes(archive, "QF_NIA") == {"fam/a.smt2": len(b"(check-sat)")}
