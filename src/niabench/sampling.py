"""Random sampling of planted assignments and terms."""

from __future__ import annotations

import random
from typing import Sequence

from .config import GenConfig
from .formula import BinOp, Const, Term, Var
from .simplify import simplify_term

MAX_TERM_TRIES = 1000


def variable_names(n: int) -> tuple[str, ...]:
    return tuple(f"x{i}" for i in range(1, n + 1))


def sample_assignment(cfg: GenConfig, rng: random.Random) -> dict[str, int]:
    """Sample the hidden assignment σ: log-uniform magnitude, random sign."""
    sigma = {}
    for name in variable_names(cfg.num_vars):
        while True:
            magnitude = round(10 ** rng.uniform(0.0, cfg.magnitude_exp))
            if cfg.value_bound is None or magnitude <= cfg.value_bound:
                break
        sigma[name] = magnitude * rng.choice((-1, 1))
    return sigma


def sample_const(cfg: GenConfig, rng: random.Random, min_abs: int = 0) -> Const:
    """A constant in [-const_max, const_max] with |c| >= min_abs."""
    while True:
        value = rng.randint(-cfg.const_max, cfg.const_max)
        if abs(value) >= min_abs:
            return Const(value)


def _sample_leaf(cfg: GenConfig, rng: random.Random, variables: Sequence[str]) -> Term:
    if rng.random() < cfg.leaf_var_prob:
        return Var(rng.choice(variables))
    return sample_const(cfg, rng)


def sample_term(cfg: GenConfig, rng: random.Random, variables: Sequence[str], depth: int) -> Term:
    """Sample a term of depth at most `depth` (the root is never an early leaf)."""
    if depth == 0:
        return _sample_leaf(cfg, rng, variables)
    ops, weights = zip(*cfg.op_weights)
    op = rng.choices(ops, weights)[0]
    child_depth = depth - 1

    def child() -> Term:
        if child_depth > 0 and rng.random() < cfg.stop_prob:
            return _sample_leaf(cfg, rng, variables)
        return sample_term(cfg, rng, variables, child_depth)

    if op in ("div", "mod"):
        return BinOp(op, child(), sample_const(cfg, rng, min_abs=2))
    if op == "scale":
        return BinOp("*", sample_const(cfg, rng, min_abs=2), child())
    return BinOp(op, child(), child())


def sample_term_with_degree(
    cfg: GenConfig,
    rng: random.Random,
    variables: Sequence[str],
    min_degree: int,
) -> Term:
    """Rejection-sample a simplified term with min_degree <= degree <= cfg.max_degree."""
    for _ in range(MAX_TERM_TRIES):
        term = simplify_term(sample_term(cfg, rng, variables, cfg.max_depth))
        if min_degree <= term.degree() <= cfg.max_degree:
            return term
    raise RuntimeError(
        f"no term with degree in [{min_degree}, {cfg.max_degree}] after {MAX_TERM_TRIES} tries; "
        "increase max_depth or relax the degree bounds"
    )
