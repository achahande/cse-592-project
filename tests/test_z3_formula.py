import random
import re

import pytest

from niabench.answers import failed_constraints, parse_answer
from niabench.config import GenConfig
from niabench.formula import euclid_div, euclid_mod
from niabench.generator import generate
from niabench.llm.prompts import prompt_for_benchmark
from niabench.smtlib import to_smtlib
from niabench.storage import write_benchmark
from niabench.z3_formula import failed_constraints_z3, load_z3, render_z3, render_z3_document

ULTIMATE = """(set-logic QF_NIA)
(declare-fun |main_~y~0#1| () Int)
(declare-fun |main_~z~0#1| () Int)
(assert (let ((_cse0 (div (* (- 1) |main_~z~0#1|) 6)))
  (and (= (+ 12 (* |main_~z~0#1| |main_~z~0#1|)) (+ (* |main_~y~0#1| 12) (* 6 |main_~z~0#1|)))
       (< (+ _cse0 1) 0))))
(assert (not (= (mod (* 5 |main_~z~0#1|) 6) 0)))
(check-sat)
"""


def _python(line: str) -> str:
    """Turn a rendered constraint into Python (for formulas without ite/implies/distinct(...))."""
    line = re.sub(r"(?<![<>!=])=(?!=)", "==", line).replace("^", "**")
    return re.sub(r"\b(div|mod)\(", r"_\1(", line)


def test_load_renames_variables_in_order_of_appearance():
    f = load_z3(ULTIMATE)
    assert f.original == {"x1": "main_~z~0#1", "x2": "main_~y~0#1"}
    assert len(f.constraints) == 3  # the top-level `and` is split


def test_render_ultimate_style_formula():
    text = render_z3_document(load_z3(ULTIMATE), "Benchmark 000001")
    assert "1. 12 + x1^2 = x2*12 + 6*x1" in text
    assert "2. div(-x1, 6) + 1 < 0" in text
    assert "3. not (mod(5*x1, 6) = 0)" in text
    assert "Euclidean" in text and "Benchmark 000001" in text


def test_render_other_constructs():
    smt2 = """(declare-fun a () Int)(declare-fun b () Int)(declare-fun c () Int)(declare-fun p () Bool)
    (assert (or p (distinct a b c)))
    (assert (=> p (>= (ite (> a 0) a (- a)) (- b c))))
    (assert (= (- a (- b c)) (* (- 2) a b)))"""
    f = load_z3(smt2)
    assert f.int_names == ["x1", "x2", "x3"] and f.bool_names == ["b1"]
    lines, division = render_z3(f)
    assert lines == [
        "b1 or distinct(x1, x2, x3)",
        "b1 implies (if x1 > 0 then x1 else -x1) >= x2 - x3",
        "x1 - (x2 - x3) = -2*x1*x2",
    ]
    assert not division


@pytest.mark.parametrize("seed", range(40))
def test_rendering_and_checking_agree_with_formula_semantics(seed):
    cfg = GenConfig(num_vars=3, num_clauses=3, max_clause_width=3, magnitude_exp=1.5)
    formula, sigma = generate(cfg, random.Random(seed))
    f = load_z3(to_smtlib(formula))
    rename = {new: old for new, old in f.original.items()}
    assert failed_constraints_z3(f, {new: sigma[old] for new, old in rename.items()}) == []

    lines, _ = render_z3(f)
    code = [compile(_python(line), "<constraint>", "eval") for line in lines]
    rng = random.Random(seed)
    for _ in range(15):
        point = {v: rng.randint(-30, 30) for v in formula.variables}
        new_point = {new: point[old] for new, old in rename.items()}
        failed = failed_constraints_z3(f, new_point)
        rendered = [i for i, c in enumerate(code, start=1)
                    if not eval(c, {"_div": euclid_div, "_mod": euclid_mod}, dict(new_point))]
        assert failed == rendered
        assert (failed == []) == formula.evaluate(point)


def test_checking_errors():
    f = load_z3(ULTIMATE)
    with pytest.raises(ValueError):
        failed_constraints_z3(f, {"x1": 1})
    with pytest.raises(ValueError):
        load_z3("(declare-fun f (Int) Int)(assert (= (f 1) 2))")
    with pytest.raises(ValueError):
        load_z3("(assert (= x 1))")


def test_parse_answer():
    reply = "Let me think... x1 = 3 is wrong.\nFinal answer:\nx1 = -12\nx2 = 7\nb1 = true\n"
    assert parse_answer(reply) == {"x1": -12, "x2": 7, "b1": True}


def test_failed_constraints_dispatches_on_parser():
    cubes = "(declare-fun x () Int)(declare-fun y () Int)(declare-fun z () Int)" \
            "(assert (= (+ (* x x x) (* y y y) (* z z z)) 29))(assert (< x y))"
    assert failed_constraints(cubes, {"x": 1, "y": 1, "z": 3}) == [2]
    assert failed_constraints(cubes, {"x": 1, "y": 3, "z": 1}) == []
    # ULTIMATE is unsat (z must be 0 mod 6 by the first constraint, which the third forbids); x1 = z, x2 = y
    assert failed_constraints(ULTIMATE, {"x1": 12, "x2": 7}) == [3]
    assert failed_constraints(ULTIMATE, {"x1": 6, "x2": 1}) == [2, 3]


def test_prompt_for_benchmark_uses_z3_path(tmp_path):
    folder = write_benchmark(tmp_path, 1, ULTIMATE, None, {"id": "000001"})
    messages, _ = prompt_for_benchmark("full_model/naive_v1", folder)
    text = messages[-1]["content"]
    assert "x1, x2" in text and "1. 12 + x1^2 = x2*12 + 6*x1" in text and "Euclidean" in text
    assert "ULTIMATE" not in text and "main_" not in text
