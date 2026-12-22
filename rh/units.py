"""Unit checks of a tradeoff spec's ``expr`` relations, when Pint is installed.

The runner computes with bare numbers, so a relation that mixes dimensions, or
(with nothing in it that could convert) scales such as cm and mm, gives a wrong
answer without a word. :func:`check_units` finds that before the run. It needs
the ``units`` extra of ``rh`` and does nothing without it.

What is checked, per ``expr`` relation:

- dimensions: of sums, comparisons, ``min``/``max``, function arguments and the
  result against the target's ``unit``;
- scale, only in a relation with no number (``pi`` included) to convert with.

What is not: variables without a ``unit`` (or with one Pint does not know), ``fn``
relations, and offset units such as ``degC``. Whatever cannot be told passes.
Counting units (``px``, ``pixel``) count as pure numbers.
"""

from __future__ import annotations

import ast
import math
from functools import lru_cache
from typing import Mapping

_COUNTING_UNITS = ("px", "pixel", "pixels")
_ANY = "any"  # a bare number: it takes whatever unit its place asks for
_DIMENSIONLESS_ARG = ("exp", "log", "log10", "sin", "cos", "tan", "atan")
_SAME_UNIT_AS_ARG = ("abs", "floor", "ceil", "round")
_SAME_UNIT_ARGS = ("min", "max", "atan2")


@lru_cache(maxsize=1)
def _registry():
    try:
        import pint
    except ImportError:
        return None
    return pint.UnitRegistry()


def _quantity(ureg, unit):
    """One of ``unit`` as a quantity, or None when that cannot be told."""
    if unit is None:
        return None
    text = str(unit).strip()
    if text in _COUNTING_UNITS:
        text = "count"
    try:
        q = ureg.Quantity(1.0, ureg.parse_units(text))
        q.to_base_units()  # offset and logarithmic units cannot be multiplied
        if not q._is_multiplicative:
            return None
    except Exception:  # Pint raises many kinds for a unit it cannot read
        return None
    return q


def check_units(spec: Mapping, order: list[str]) -> None:
    """Raise ``ValueError`` for a relation of ``spec`` whose units cannot be right.

    ``order`` lists the derived variables with each after those it reads.
    """
    ureg = _registry()
    if ureg is None:
        return
    variables = spec["variables"]
    known = {k: _quantity(ureg, v.get("unit")) for k, v in variables.items()}
    for target in order:
        expr = spec["relations"][target].get("expr")
        if expr is None:
            continue
        tree = ast.parse(expr.replace("^", "**"), mode="eval")
        converts = any(
            (isinstance(n, ast.Constant) and not _is_exponent(tree, n))
            or (isinstance(n, ast.Name) and n.id == "pi" and n.id not in variables)
            for n in ast.walk(tree)
        )
        walk = _Walker(ureg, known, strict_scale=not converts)
        try:
            found = walk(tree.body)
            declared = known.get(target)
            if declared is None:
                if "unit" not in variables.get(target, {}):
                    known[target] = None if found is _ANY else found
            elif found is not None and found is not _ANY:
                walk.agree(found, declared, "the result", "the declared unit")
        except _Mismatch as e:
            raise ValueError(f"units of {target!r} = {expr!r}: {e}") from None


def _is_exponent(tree, node) -> bool:
    return any(
        isinstance(n, ast.BinOp) and isinstance(n.op, ast.Pow) and n.right is node
        for n in ast.walk(tree)
    )


class _Mismatch(Exception):
    pass


class _Walker:
    """The unit of an expression: a quantity of magnitude 1-ish, ``_ANY`` or None."""

    def __init__(self, ureg, known, *, strict_scale: bool):
        self.ureg, self.known, self.strict_scale = ureg, known, strict_scale

    def one(self):
        return self.ureg.Quantity(1.0, self.ureg.dimensionless)

    def agree(self, a, b, what_a="one side", what_b="the other"):
        """The unit two values have in common."""
        if a is _ANY:
            return b
        if b is _ANY:
            return a
        if a is None or b is None:
            return None
        if a.dimensionality != b.dimensionality:
            raise _Mismatch(
                f"{what_a} is {a.units:~}, {what_b} {b.units:~}: different dimensions"
            )
        factor = self.ureg.Quantity(1.0, a.units).to(b.units).magnitude
        if self.strict_scale and not math.isclose(factor, 1.0, rel_tol=1e-9):
            raise _Mismatch(
                f"{what_a} is {a.units:~}, {what_b} {b.units:~}: off by a factor "
                f"of {factor:g} and no number in the expression converts it"
            )
        return b

    def pure(self, value, what):
        """A value that must be a pure number: an exponent, an argument of ``exp``."""
        if value is None or value is _ANY:
            return
        self.agree(value, self.one(), what, "what is needed there")

    def __call__(self, node):
        if isinstance(node, ast.Constant):
            return _ANY
        if isinstance(node, ast.Name):
            if node.id not in self.known:
                return _ANY  # a constant such as pi
            return self.known[node.id]
        if isinstance(node, ast.UnaryOp):
            return self(node.operand)
        if isinstance(node, ast.Compare):
            self.agree(self(node.left), self(node.comparators[0]))
            return self.one()
        if isinstance(node, ast.BinOp):
            return self.binary(node)
        if isinstance(node, ast.Call):
            return self.call(node.func.id, [self(a) for a in node.args])
        return None

    def binary(self, node):
        left, right = self(node.left), self(node.right)
        if isinstance(node.op, (ast.Add, ast.Sub, ast.Mod)):
            return self.agree(left, right)
        if isinstance(node.op, ast.Pow):
            self.pure(right, "the exponent")
            if left is _ANY:
                return _ANY
            power = _number(node.right)
            if power is None:  # an exponent that varies: only for a pure base
                self.pure(left, "the base of a variable exponent")
                return None if left is None else self.one()
            return None if left is None else left**power
        if left is None or right is None:
            return None
        if left is _ANY and right is _ANY:
            return _ANY
        left = self.one() if left is _ANY else left
        right = self.one() if right is _ANY else right
        if isinstance(node.op, ast.Mult):
            return left * right
        if isinstance(node.op, ast.Div):
            return left / right
        return None  # floor division and others: cannot tell

    def call(self, name, args):
        if name in _DIMENSIONLESS_ARG:
            self.pure(args[0], f"the argument of {name}")
            return self.one()
        if name in _SAME_UNIT_AS_ARG:
            return args[0]
        if name in _SAME_UNIT_ARGS:
            common = args[0]
            for other in args[1:]:
                common = self.agree(common, other)
            return self.one() if name == "atan2" else common
        if name == "sqrt":
            a = args[0]
            return a if a is None or a is _ANY else a**0.5
        return None


def _number(node):
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        inner = _number(node.operand)
        return None if inner is None else -inner
    return None
