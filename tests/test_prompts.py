import pytest

from niabench.formula import Atom, BinOp, Clause, Const, Formula, Literal, Var
from niabench.llm.prompts import PROMPTS_DIR, PromptTemplate, formula_values, load_prompt, prompt_for_benchmark
from niabench.smtlib import to_smtlib
from niabench.storage import FORMULA_FILE

ALL_PROMPTS = sorted(p.relative_to(PROMPTS_DIR).with_suffix("").as_posix() for p in PROMPTS_DIR.rglob("*.txt"))


def _formula(with_mod: bool) -> Formula:
    x, y = Var("x1"), Var("x2")
    lhs = BinOp("mod", x, Const(7)) if with_mod else BinOp("*", x, y)
    return Formula(("x1", "x2"), (Clause((Literal(Atom("=", lhs, Const(3))),)),))


def test_repo_has_both_tasks():
    assert {"full_model/naive_v1", "single_variable/naive_v1"} <= set(ALL_PROMPTS)


@pytest.mark.parametrize("name", ALL_PROMPTS)
@pytest.mark.parametrize("with_mod", [False, True])
def test_every_prompt_renders(name, with_mod):
    messages = load_prompt(name).render(**formula_values(_formula(with_mod)))
    assert messages[-1]["role"] == "user"
    text = "\n".join(m["content"] for m in messages)
    assert "{{" not in text and "1. " in text and "x1, x2" in text
    assert ("Euclidean" in text) == with_mod
    assert "\n\n\n" not in text


def test_parse_sections_and_hash():
    t = PromptTemplate.parse("t", "### system\nS\n\n### user\nU {{a}}\n")
    assert (t.system, t.user) == ("S", "U {{a}}")
    assert t.render(a=1) == [{"role": "system", "content": "S"}, {"role": "user", "content": "U 1"}]
    assert t.sha256 != PromptTemplate.parse("t", "### user\nU\n").sha256


def test_bad_templates():
    with pytest.raises(ValueError):
        PromptTemplate.parse("t", "### system\nonly system\n")
    with pytest.raises(KeyError, match="nope"):
        PromptTemplate.parse("t", "### user\n{{nope}}\n").render()
    with pytest.raises(FileNotFoundError):
        load_prompt("does/not_exist")


def test_prompt_for_benchmark(tmp_path):
    (tmp_path / FORMULA_FILE).write_text(to_smtlib(_formula(False), status="sat"))
    messages, template = prompt_for_benchmark("full_model/naive_v1", tmp_path)
    assert template.name == "full_model/naive_v1"
    assert "1. x1*x2 = 3" in messages[-1]["content"]
