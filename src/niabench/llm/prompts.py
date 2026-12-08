"""Loading and filling prompt templates from the repo's prompts/ folder (see prompts/README.md)."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

from ..formula import Formula
from ..readable import DIVISION_NOTE, render_constraints, uses_division
from ..simplify import simplify_formula
from ..smtlib import from_smtlib_plain
from ..storage import FORMULA_FILE
from ..z3_formula import Z3Formula, load_z3, render_z3
from .base import Message

PROMPTS_DIR = Path(__file__).resolve().parents[3] / "prompts"
_SECTION = re.compile(r"^### (system|user)\s*$", re.MULTILINE)
_PLACEHOLDER = re.compile(r"\{\{(\w+)\}\}")


@dataclass(frozen=True)
class PromptTemplate:
    name: str  # e.g. "full_model/naive_v1"
    user: str
    system: str | None
    sha256: str  # hash of the template file; record it with every result

    @classmethod
    def parse(cls, name: str, text: str) -> "PromptTemplate":
        parts = _SECTION.split(text)
        if parts[0].strip():
            raise ValueError(f"prompt {name!r}: text before the first '### system' / '### user' header")
        sections = dict(zip(parts[1::2], (body.strip() for body in parts[2::2])))
        if "user" not in sections:
            raise ValueError(f"prompt {name!r} has no '### user' section")
        return cls(name, sections["user"], sections.get("system"), hashlib.sha256(text.encode()).hexdigest())

    def render(self, **values: object) -> list[Message]:
        messages: list[Message] = []
        if self.system:
            messages.append({"role": "system", "content": _fill(self.system, values, self.name)})
        messages.append({"role": "user", "content": _fill(self.user, values, self.name)})
        return messages


def _fill(text: str, values: dict[str, object], name: str) -> str:
    def substitute(match: re.Match) -> str:
        key = match.group(1)
        if key not in values:
            raise KeyError(f"prompt {name!r} uses unknown placeholder {{{{{key}}}}}")
        return str(values[key])

    filled = _PLACEHOLDER.sub(substitute, text)
    return re.sub(r"\n{3,}", "\n\n", filled).strip()  # collapse gaps left by empty placeholders


def load_prompt(name: str, root: Path = PROMPTS_DIR) -> PromptTemplate:
    """Load a template by name, e.g. "full_model/naive_v1" -> prompts/full_model/naive_v1.txt."""
    path = root / f"{name}.txt"
    if not path.is_file():
        raise FileNotFoundError(f"no prompt {name!r} at {path}")
    return PromptTemplate.parse(name, path.read_text())


def formula_values(formula: Formula) -> dict[str, object]:
    """Placeholder values for a formula (simplified for readability)."""
    formula = simplify_formula(formula)
    return {
        "variables": ", ".join(formula.variables),
        "num_vars": len(formula.variables),
        "constraints": render_constraints(formula),
        "notes": DIVISION_NOTE if uses_division(formula) else "",
    }


def z3_formula_values(formula: Z3Formula) -> dict[str, object]:
    """Placeholder values for a formula read through Z3 (renamed variables, as in its formula.txt)."""
    lines, division = render_z3(formula)
    return {
        "variables": ", ".join(formula.variables),
        "num_vars": len(formula.variables),
        "constraints": "\n".join(f"{i}. {line}" for i, line in enumerate(lines, start=1)),
        "notes": DIVISION_NOTE if division else "",
    }


def prompt_for_benchmark(name: str, folder: Path, root: Path = PROMPTS_DIR) -> tuple[list[Message], PromptTemplate]:
    """Fill the named prompt from a benchmark folder's formula.smt2 (through Z3 if our parser cannot read it)."""
    template = load_prompt(name, root)
    smt2 = (folder / FORMULA_FILE).read_text(encoding="utf-8")
    try:
        values = formula_values(from_smtlib_plain(smt2))
    except ValueError:
        values = z3_formula_values(load_z3(smt2))
    return template.render(**values), template
