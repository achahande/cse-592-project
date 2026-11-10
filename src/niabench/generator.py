"""Formula generation with a planted model.

Every clause gets at least one literal that is true under the hidden
assignment σ, so σ satisfies the whole formula by construction.
"""

from __future__ import annotations

import random
from typing import Sequence

from .config import GenConfig
from .formula import RELATIONS, Assignment, Atom, Clause, Const, Formula, Literal
from .sampling import sample_assignment, sample_term_with_degree, variable_names


def _equality(cfg: GenConfig, rng: random.Random, variables: Sequence[str],
              sigma: Assignment, truth: bool) -> Atom:
    """t = eval_σ(t), or t = eval_σ(t) + offset when the atom must be false."""
    term = sample_term_with_degree(cfg, rng, variables, cfg.min_degree)
    value = term.evaluate(sigma)
    if not truth:
        value += rng.choice((-1, 1)) * rng.randint(1, cfg.const_max)
    return Atom("=", term, Const(value))


def _comparison(cfg: GenConfig, rng: random.Random, variables: Sequence[str],
                sigma: Assignment, truth: bool) -> Atom:
    """Compare two random terms with a relation whose truth under σ is `truth`."""
    lhs = sample_term_with_degree(cfg, rng, variables, 1)
    rhs = sample_term_with_degree(cfg, rng, variables, 1)
    candidates = [Atom(rel, a, b) for rel in RELATIONS for a, b in ((lhs, rhs), (rhs, lhs))]
    return rng.choice([atom for atom in candidates if atom.evaluate(sigma) == truth])


def sample_literal(cfg: GenConfig, rng: random.Random, variables: Sequence[str],
                   sigma: Assignment, truth: bool) -> Literal:
    """A literal whose truth value under σ is `truth`."""
    negated = rng.random() < cfg.negation_prob
    atom_truth = truth != negated
    if rng.random() < cfg.eq_fraction:
        atom = _equality(cfg, rng, variables, sigma, atom_truth)
    else:
        atom = _comparison(cfg, rng, variables, sigma, atom_truth)
    return Literal(atom, negated)


def sample_clause(cfg: GenConfig, rng: random.Random, variables: Sequence[str],
                  sigma: Assignment) -> Clause:
    """A clause with one literal true under σ and the rest of random truth value."""
    width = rng.randint(1, cfg.max_clause_width)
    truths = [True] + [rng.random() < 0.5 for _ in range(width - 1)]
    literals = [sample_literal(cfg, rng, variables, sigma, t) for t in truths]
    rng.shuffle(literals)
    return Clause(tuple(literals))


def generate(cfg: GenConfig, rng: random.Random) -> tuple[Formula, dict[str, int]]:
    """Sample a hidden assignment σ and a formula that σ satisfies."""
    variables = variable_names(cfg.num_vars)
    sigma = sample_assignment(cfg, rng)
    clauses = tuple(sample_clause(cfg, rng, variables, sigma) for _ in range(cfg.num_clauses))
    formula = Formula(variables, clauses)
    if not formula.evaluate(sigma):  # guaranteed by construction; guard against regressions
        raise AssertionError("planted assignment does not satisfy the generated formula")
    return formula, sigma
