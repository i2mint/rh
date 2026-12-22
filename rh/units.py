"""Unit warnings for a tradeoff spec's ``expr`` relations, when Pint is installed.

The runner computes with bare numbers, so a relation that mixes dimensions, or
scales such as cm and mm, gives a wrong answer without a word. :func:`check_units`
warns about that (:class:`UnitWarning`) before the run. It needs the ``units``
extra of ``rh`` and does nothing without it. To stop on a finding instead::

    warnings.filterwarnings("error", category=UnitWarning)

What is checked, per ``expr`` relation: sums, comparisons, ``min``/``max``,
arguments of ``exp`` and trigonometry, and the result against the target's
``unit``. Scale is checked only in a relation with no number in it.

Whatever cannot be told passes: a variable without a ``unit`` (or with one that is
unknown here), and anything multiplied or divided by a number, since the number
may carry a unit (``9.81 * m``, ``t / 30``). ``fn`` relations, ``constraints``,
offset units such as ``degC``, ``log``/``log10`` (a fitted law such as\n``20 * log10(d)`` implies a reference) and powers with a varying exponent are\nnot looked at. ``px`` and ``pixel`` count as
pure numbers.
"""

from __future__ import annotations

import ast
import math
import operator
import re
import warnings
from functools import lru_cache
from typing import Mapping

_COUNTING = re.compile(r"\b(?:px|pixels?)\b")
# strings Pint reads as something a spec is unlikely to mean (foot per second, molar)
_MISREAD = re.compile(r"\b(?:fps|ppi|PPI|dpi|DPI|bpp|Mpx|MP|M|rev|rpm)\b")
_ANY = "any"  # a bare number: it takes whatever unit its place asks for
_DIMENSIONLESS_ARG = ("exp", "sin", "cos", "tan", "atan")
_SAME_UNIT_AS_ARG = ("abs", "floor", "ceil", "round")
_SAME_UNIT_ARGS = ("min", "max", "atan2")


class UnitWarning(UserWarning):
    """A relation whose declared units do not agree with each other."""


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
    text = str(unit).strip().replace("\u00b2", "^2").replace("\u00b3", "^3")
    if _MISREAD.search(text):
        return None
    try:
        q = ureg.Quantity(1.0, ureg.parse_units(_COUNTING.sub("count", text)))
        q * q  # offset and logarithmic units cannot be multiplied
    except Exception:  # Pint raises many kinds for a unit it cannot read
        return None
    return q


def check_units(spec: Mapping, order: list[str]) -> None:
    """Warn for each relation of ``spec`` whose units cannot be right.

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
        try:
            _check_relation(ureg, known, variables, target, expr)
        except _Mismatch as e:
            warnings.warn(
                f"units of {target!r} = {expr!r}: {e}", UnitWarning, stacklevel=3
            )
        except (
            Exception
        ):  # an expression `evaluate` will refuse, or Pint: never ours to raise
            continue


def _check_relation(ureg, known, variables, target, expr) -> None:
    tree = ast.parse(expr.replace("^", "**"), mode="eval")
    exponents = {
        id(n)
        for power in ast.walk(tree)
        if isinstance(power, ast.BinOp) and isinstance(power.op, ast.Pow)
        for n in ast.walk(power.right)
    }
    converts = any(
        (isinstance(n, ast.Constant) and id(n) not in exponents)
        or (isinstance(n, ast.Name) and n.id == "pi" and n.id not in variables)
        for n in ast.walk(tree)
    )
    walk = _Walker(ureg, known, strict_scale=not converts)
    found = walk(tree.body)
    declared = known.get(target)
    if "unit" not in variables.get(target, {}):  # carried on to who reads it
        known[target] = None if found is _ANY else found
    elif declared is not None and found is not None and found is not _ANY:
        walk.agree(found, declared, "the result", "the declared unit")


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
        if value.dimensionality != self.one().dimensionality:
            raise _Mismatch(f"{what} is {value.units:~}: a pure number is needed")
        self.agree(value, self.one(), what, "a pure number")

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
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.args:
            return self.call(node.func.id, [self(a) for a in node.args])
        return None

    def binary(self, node):
        left, right = self(node.left), self(node.right)
        if isinstance(node.op, (ast.Add, ast.Sub, ast.Mod)):
            return self.agree(left, right)
        if isinstance(node.op, ast.Pow):
            power = _number(node.right)
            if power is None:  # a varying exponent: compound growth, a fitted law
                return None
            return left if left is None or left is _ANY else left**power
        if left is _ANY and right is _ANY:
            return _ANY
        if left is None or right is None or left is _ANY or right is _ANY:
            return None  # a number may carry a unit: nothing can be told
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
    """The value of an expression made of numbers only, such as ``1 / 3``; else None."""
    if isinstance(node, ast.Constant):
        return node.value if isinstance(node.value, (int, float)) else None
    if isinstance(node, ast.UnaryOp):
        inner = _number(node.operand)
        return (
            None
            if inner is None
            else -inner
            if isinstance(node.op, ast.USub)
            else inner
        )
    if isinstance(node, ast.BinOp) and isinstance(
        node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)
    ):
        left, right = _number(node.left), _number(node.right)
        if (
            left is None
            or right is None
            or (isinstance(node.op, ast.Div) and not right)
        ):
            return None
        ops = {
            ast.Add: operator.add,
            ast.Sub: operator.sub,
            ast.Mult: operator.mul,
            ast.Div: operator.truediv,
        }
        return ops[type(node.op)](left, right)
    return None
