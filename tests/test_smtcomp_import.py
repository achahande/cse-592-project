import io
import json
import tarfile

import pytest

from niabench.smtcomp import SOLVED_SAT, UNSOLVED_SAT, Attempt, IndexRow
from niabench.smtcomp_import import SUBSETS, Subset, import_subset, read_instances, select
from niabench.storage import FORMULA_FILE, META_FILE, READABLE_FILE

CUBES = "(declare-fun x () Int)(declare-fun y () Int)(declare-fun z () Int)\n" \
        "(assert (= (+ (* x x x) (* y y y) (* z z z)) 42))\n(check-sat)\n"
WITH_LET = "(declare-fun |weird name| () Int)\n(assert (let ((a (* |weird name| |weird name|))) (= a 4)))\n(check-sat)\n"
UNREADABLE = "(declare-fun f (Int) Int)\n(assert (= (f 1) 4))\n(check-sat)\n"


def _row(path, tier=UNSOLVED_SAT, status="sat", size=100):
    return IndexRow(path=path, family=path.split("/", 1)[0], status=status, asserts=1, bytes=size,
                    years_run="2025", attempts=1, solves=0, best_solve_s=None, tier=tier)


ROWS = [
    _row("math/STC_0042.smt2"),
    _row("math/TA_04.smt2", size=5000),
    _row("math/STC_0001.smt2", tier=SOLVED_SAT),
    _row("other/STC_0003.smt2"),
    _row("math/LET_01.smt2"),
    _row("math/UF_01.smt2"),
]


def _archive(tmp_path, files):
    zstandard = pytest.importorskip("zstandard")
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w") as tar:
        for path, text in files.items():
            data = text.encode()
            info = tarfile.TarInfo(f"non-incremental/QF_NIA/{path}")
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    archive = tmp_path / "QF_NIA.tar.zst"
    archive.write_bytes(zstandard.ZstdCompressor().compress(raw.getvalue()))
    return archive


def test_select_filters_by_tier_family_prefix_and_size():
    subset = Subset("t", "test", tiers=(UNSOLVED_SAT,), families=("math",), name_prefix="STC_")
    assert [r.path for r in select(ROWS, subset)] == ["math/STC_0042.smt2"]
    small = Subset("t", "test", tiers=(UNSOLVED_SAT,), families=("math",), max_bytes=1000)
    assert [r.path for r in select(ROWS, small)] == ["math/LET_01.smt2", "math/STC_0042.smt2", "math/UF_01.smt2"]


def test_select_sampling_is_reproducible():
    rows = [_row(f"math/STC_{i:04d}.smt2") for i in range(50)]
    subset = Subset("t", "test", tiers=(UNSOLVED_SAT,), families=("math",), sample=10)
    first = select(rows, subset, seed=1)
    assert len(first) == 10 and first == sorted(first, key=lambda r: r.path)
    assert select(rows, subset, seed=1) == first
    assert select(rows, subset, seed=2) != first


def test_predefined_subsets_are_named_by_their_keys():
    assert all(name == subset.name for name, subset in SUBSETS.items())


def test_read_instances(tmp_path):
    archive = _archive(tmp_path, {"math/STC_0042.smt2": CUBES, "math/TA_04.smt2": "x"})
    assert read_instances(archive, "QF_NIA", ["math/STC_0042.smt2"]) == {"math/STC_0042.smt2": CUBES}
    with pytest.raises(KeyError):
        read_instances(archive, "QF_NIA", ["math/missing.smt2"])


def test_import_subset_writes_benchmark_folders(tmp_path):
    archive = _archive(tmp_path, {"math/STC_0042.smt2": CUBES, "math/LET_01.smt2": WITH_LET, "math/UF_01.smt2": UNREADABLE})
    attempts = {"math/STC_0042.smt2": [Attempt(2025, "cvc5", "timeout", 1200.0), Attempt(2024, "yices", "unknown", 3.0)]}
    subset = Subset("t", "test", tiers=(UNSOLVED_SAT,), families=("math",), max_bytes=1000)
    let_folder, cubes_folder, uf_folder = import_subset(archive, "QF_NIA", ROWS, attempts, subset, tmp_path / "out")

    assert cubes_folder == tmp_path / "out" / "t" / "000002"
    assert (cubes_folder / FORMULA_FILE).read_text(encoding="utf-8") == CUBES
    assert "x^3 + y^3 + z^3 = 42" in (cubes_folder / READABLE_FILE).read_text(encoding="utf-8")
    meta = json.loads((cubes_folder / META_FILE).read_text(encoding="utf-8"))
    assert meta["ground_truth"] == "sat"
    assert meta["source"]["path"] == "math/STC_0042.smt2"
    assert [r["year"] for r in meta["competition"]["runs"]] == [2024, 2025]
    assert meta["formula"]["num_vars"] == 3

    assert "1. x1^2 = 4" in (let_folder / READABLE_FILE).read_text(encoding="utf-8")
    let_meta = json.loads((let_folder / META_FILE).read_text(encoding="utf-8"))
    assert let_meta["formula"]["parser"] == "z3" and let_meta["formula"]["variables"] == {"x1": "weird name"}

    assert not (uf_folder / READABLE_FILE).exists()
    assert "formula" not in json.loads((uf_folder / META_FILE).read_text(encoding="utf-8"))

    with pytest.raises(FileExistsError):
        import_subset(archive, "QF_NIA", ROWS, attempts, subset, tmp_path / "out")
