"""Unit checks of a tradeoff spec at load (rh.units); they need Pint."""

import sys

import pytest

pytest.importorskip("numpy")
pytest.importorskip("scipy")

from rh import units
from rh.tradeoff import run


def _spec(expr, *, unit="mm", a="mm", b="mm"):
    variables = {
        "a": {"kind": "design", "default": 2, "unit": a},
        "b": {"kind": "design", "default": 3, "unit": b},
        "y": {"kind": "derived", "unit": unit},
    }
    return {"variables": variables, "relations": {"y": {"expr": expr}}}


def test_without_pint_nothing_is_checked(monkeypatch):
    monkeypatch.setitem(sys.modules, "pint", None)  # makes `import pint` fail
    units._registry.cache_clear()
    try:
        out = run(_spec("a + b", b="s"), n=10)
        assert out.samples["base"]["y"][0] == 5
    finally:
        units._registry.cache_clear()


@pytest.mark.parametrize(
    "expr, kw",
    [
        ("a + b", {}),
        ("a * b", {"unit": "mm^2"}),
        ("a / b", {"unit": "px"}),
        ("sqrt(a * b) + max(a, b)", {}),
        ("a / 10 + b", {"unit": "cm", "b": "cm"}),  # a number converts
        ("a + 5", {}),  # 5 takes the unit it is added to
        ("sin(a * pi / 180) * b", {"a": "deg"}),
        ("a ** 2 + b * b", {"unit": "mm^2"}),
        ("a + b", {"unit": "USD_of_2026", "a": "widgets", "b": None}),  # unreadable
        ("a + b", {"unit": "degC", "a": "degC", "b": "degC"}),  # offset units
        ("(a > b) * a", {}),
    ],
)
def test_what_can_be_right_passes(expr, kw):
    pytest.importorskip("pint")
    run(_spec(expr, **kw), n=10)


@pytest.mark.parametrize(
    "expr, kw, message",
    [
        ("a + b", {"b": "s"}, "different dimensions"),
        ("a > b", {"b": "s", "unit": None}, "different dimensions"),
        ("min(a, b)", {"b": "kg"}, "different dimensions"),
        ("a * b", {}, "the result .* different dimensions"),
        ("a + b", {"b": "cm"}, "off by a factor"),
        ("a + b", {"unit": "m"}, "off by a factor"),
        ("sin(a) * b", {"a": "deg"}, "off by a factor"),
        ("exp(a)", {"unit": None}, "argument of exp"),
        ("2 ** a", {"unit": None}, "exponent"),
    ],
)
def test_what_cannot_be_right_is_refused(expr, kw, message):
    pytest.importorskip("pint")
    with pytest.raises(ValueError, match=message):
        run(_spec(expr, **kw), n=10)


def test_an_inferred_unit_is_carried_to_the_next_relation():
    pytest.importorskip("pint")
    spec = _spec("a * b", unit=None)
    del spec["variables"]["y"]["unit"]
    spec["variables"]["z"] = {"kind": "derived", "unit": "mm"}
    spec["relations"]["z"] = {"expr": "y + a"}
    with pytest.raises(ValueError, match="'z'"):
        run(spec, n=10)
