"""Unit checks of a tradeoff spec at load (rh.units); they need Pint."""

import sys
import warnings

import pytest

pytest.importorskip("numpy")
pytest.importorskip("scipy")

from rh import units
from rh.tradeoff import run
from rh.units import UnitWarning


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


def _run_strictly(spec):
    with warnings.catch_warnings():
        warnings.simplefilter("error", UnitWarning)
        return run(spec, n=10)


@pytest.mark.parametrize(
    "expr, kw",
    [
        ("a + b", {}),
        ("a * b", {"unit": "mm^2"}),
        ("a / b", {"unit": "px"}),
        ("sqrt(a * b) + max(a, b)", {}),
        ("a / 10 + b", {"unit": "cm", "b": "cm"}),  # a number converts
        ("a + 5", {}),  # 5 takes the unit it is added to
        ("9.81 * a", {"unit": "N", "a": "kg"}),  # a number that carries units
        ("exp(-a / 30)", {"unit": "1", "a": "s"}),
        ("a * b", {"unit": "px", "a": "mm", "b": "px/mm"}),
        ("a * b", {"unit": "mm", "a": "px", "b": "mm/px"}),
        ("a ^ (1 / 2) * b ^ (1 / 2)", {}),
        ("1 / a", {"unit": "s", "a": "fps"}),  # a unit Pint would misread
        ("sin(a * pi / 180) * b", {"a": "deg"}),
        ("a ** 2 + b * b", {"unit": "mm^2"}),
        ("a + b", {"unit": "USD_of_2026", "a": "widgets", "b": None}),  # unreadable
        ("a + b", {"unit": "degC", "a": "degC", "b": "degC"}),  # offset units
        ("(a > b) * a", {}),
        ("a * (1 + b) ** b", {"b": "year"}),  # compound growth
        ("a ** b", {"b": None}),  # a fitted power law
        ("20 * log10(a) + 32", {"unit": "dB", "a": "km"}),
        ("a * b", {"unit": "px\u00b2", "a": "px", "b": "px"}),
        ("a ^ (1 + 0.5)", {"unit": "mm^1.5"}),
    ],
)
def test_what_can_be_right_passes(expr, kw):
    pytest.importorskip("pint")
    _run_strictly(_spec(expr, **kw))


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
    ],
)
def test_what_cannot_be_right_is_warned_about_and_still_runs(expr, kw, message):
    pytest.importorskip("pint")
    with pytest.warns(UnitWarning, match=message):
        out = run(_spec(expr, **kw), n=10)
    assert len(out.samples["base"]["y"]) == 10


@pytest.mark.parametrize("expr", ["np.exp(a)", "exp()", "a ** 'x'"])
def test_an_expression_the_runner_refuses_is_refused_by_the_runner(expr):
    with pytest.raises((ValueError, TypeError)):
        run(_spec(expr), n=10)


def test_an_inferred_unit_is_carried_only_when_it_can_be_told():
    pytest.importorskip("pint")
    spec = _spec("a * b")
    del spec["variables"]["y"]["unit"]
    spec["variables"]["z"] = {"kind": "derived", "unit": "mm"}
    spec["relations"]["z"] = {"expr": "y + a"}
    with pytest.warns(UnitWarning, match="'z'"):
        run(spec, n=10)
    spec["relations"]["y"] = {"expr": "a / 10"}  # now in cm, or anything: unknown
    spec["variables"]["b"]["unit"] = "cm"
    spec["variables"]["z"]["unit"] = "cm"
    spec["relations"]["z"] = {"expr": "y + b"}
    _run_strictly(spec)
