"""Generator hyperparameters ("knobs") and presets."""

from __future__ import annotations

from dataclasses import dataclass, replace

# Relative weights of the operators chosen at an internal term node.
# "scale" is multiplication by a constant (c·T).
DEFAULT_OP_WEIGHTS: tuple[tuple[str, float], ...] = (
    ("*", 3.0),
    ("+", 2.0),
    ("-", 2.0),
    ("scale", 1.0),
    ("div", 0.5),
    ("mod", 0.5),
)


@dataclass(frozen=True)
class GenConfig:
    """Hyperparameters of the formula generator.

    num_vars          n  number of integer variables x1..xn
    num_clauses       m  number of clauses ANDed together
    max_clause_width  k  maximum literals per clause (1 = plain conjunction of atoms)
    max_depth         d  maximum depth of a term's expression tree
    max_degree        D  maximum polynomial degree of a term
    magnitude_exp     E  planted values have magnitude round(10**U), U ~ Uniform[0, E]
    value_bound          if set, planted values satisfy |x| <= value_bound (sampling only;
                         the bound is never asserted in the formula)
    min_degree           minimum degree of the term in each equality (keeps them non-linear)
    eq_fraction          probability that a literal's atom is an equality
    negation_prob        probability that a literal is negated
    const_max            constants are drawn from [-const_max, const_max]
    leaf_var_prob        probability that a leaf is a variable rather than a constant
    stop_prob            probability of stopping early at an internal (non-root) node
    """

    num_vars: int = 3
    num_clauses: int = 3
    max_clause_width: int = 1
    max_depth: int = 3
    max_degree: int = 3
    magnitude_exp: float = 4.0
    value_bound: int | None = None
    min_degree: int = 2
    eq_fraction: float = 0.8
    negation_prob: float = 0.2
    const_max: int = 10
    leaf_var_prob: float = 0.7
    stop_prob: float = 0.3
    op_weights: tuple[tuple[str, float], ...] = DEFAULT_OP_WEIGHTS

    def __post_init__(self) -> None:
        if self.num_vars < 1 or self.num_clauses < 1 or self.max_clause_width < 1:
            raise ValueError("num_vars, num_clauses and max_clause_width must be >= 1")
        if self.max_depth < 1:
            raise ValueError("max_depth must be >= 1")
        if not 1 <= self.min_degree <= self.max_degree:
            raise ValueError("need 1 <= min_degree <= max_degree")
        if self.magnitude_exp < 0:
            raise ValueError("magnitude_exp must be >= 0")
        if self.value_bound is not None and self.value_bound < 1:
            raise ValueError("value_bound must be >= 1")
        if self.const_max < 2:
            raise ValueError("const_max must be >= 2")
        for name in ("eq_fraction", "negation_prob", "leaf_var_prob", "stop_prob"):
            if not 0.0 <= getattr(self, name) <= 1.0:
                raise ValueError(f"{name} must be in [0, 1]")


PRESETS: dict[str, GenConfig] = {
    # Planted values in [-1000, 1000].
    "bounded": GenConfig(magnitude_exp=3.0, value_bound=1000),
    # Heavy-tailed planted values spanning 1 to 10^8.
    "unbounded": GenConfig(magnitude_exp=8.0),
}


def preset(name: str, **overrides) -> GenConfig:
    """Return a preset with the given fields overridden (None values are ignored)."""
    if name not in PRESETS:
        raise KeyError(f"unknown preset {name!r}; choose from {sorted(PRESETS)}")
    return replace(PRESETS[name], **{k: v for k, v in overrides.items() if v is not None})
