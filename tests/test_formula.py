import itertools

import pytest
import z3

from niabench.formula import Atom, BinOp, Clause, Const, Formula, Literal, Var, euclid_div, euclid_mod


@pytest.mark.parametrize("a, b", list(itertools.product(range(-9, 10), [-4, -3, -2, 2, 3, 4])))
def test_div_mod_match_z3(a, b):
    assert euclid_div(a, b) == z3.simplify(z3.IntVal(a) / z3.IntVal(b)).as_long()
    assert euclid_mod(a, b) == z3.simplify(z3.IntVal(a) % z3.IntVal(b)).as_long()


def test_division_requires_nonzero_constant():
    with pytest.raises(ValueError):
        BinOp("div", Var("x1"), Const(0))
    with pytest.raises(ValueError):
        BinOp("mod", Var("x1"), Var("x2"))


def test_degree():
    x, y, z = Var("x"), Var("y"), Var("z")
    # (x - z*(y - z)) * (x - 3y) has degree 3
    term = BinOp("*", BinOp("-", x, BinOp("*", z, BinOp("-", y, z))), BinOp("-", x, BinOp("*", Const(3), y)))
    assert term.degree() == 3
    assert BinOp("div", BinOp("*", x, y), Const(2)).degree() == 2


def test_pilot_instance_evaluates():
    x, y, z = Var("x"), Var("y"), Var("z")
    lhs = BinOp(
        "*",
        BinOp("-", x, BinOp("*", z, BinOp("-", y, z))),
        BinOp("-", BinOp("-", BinOp("-", x, BinOp("*", Const(3), y)), z), Const(5)),
    )
    formula = Formula(("x", "y", "z"), (Clause((Literal(Atom("=", lhs, Const(-377))),)),))
    sigma = {"x": 5, "y": 7, "z": 8}
    assert formula.evaluate(sigma)
    assert formula.compile()(5, 7, 8)
    assert not formula.compile()(5, 7, 9)
