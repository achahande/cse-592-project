"""Formulas with tool-generated variable names are renamed to x1, x2, ... everywhere."""

import pytest

from niabench.answers import failed_constraints
from niabench.smtlib import from_smtlib, from_smtlib_plain

ODD = """(set-logic QF_NIA)
(declare-fun |ULTIMATE.start_main_~y~0#1| () Int)
(declare-fun |ULTIMATE.start_main_~z~0#1| () Int)
(assert (= (* |ULTIMATE.start_main_~y~0#1| |ULTIMATE.start_main_~z~0#1|) 6))
(assert (> |ULTIMATE.start_main_~y~0#1| |ULTIMATE.start_main_~z~0#1|))
(assert (> |ULTIMATE.start_main_~z~0#1| 0))
(check-sat)
"""


def test_plain_parser_rejects_tool_names_but_accepts_plain_ones():
    assert from_smtlib(ODD).variables  # our parser can read it ...
    with pytest.raises(ValueError):
        from_smtlib_plain(ODD)  # ... but the plain variant refuses, so callers use the Z3 reader
    plain = ODD.replace("|ULTIMATE.start_main_~y~0#1|", "y").replace("|ULTIMATE.start_main_~z~0#1|", "z")
    assert from_smtlib_plain(plain).variables == ("y", "z")


def test_checker_uses_the_renamed_variables(tmp_path):
    from niabench.llm.prompts import prompt_for_benchmark

    (tmp_path / "formula.smt2").write_text(ODD)
    messages, _ = prompt_for_benchmark("full_model/naive_v1", tmp_path)
    text = messages[-1]["content"]
    assert "ULTIMATE" not in text and "x1" in text and "x2" in text
    assert failed_constraints(ODD, {"x1": 3, "x2": 2}) == []
