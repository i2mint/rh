"""Tests for the headless tradeoff-model runner."""

import pytest

pytest.importorskip("scipy")
pytest.importorskip("yaml")

import rh
from rh.tradeoff import evaluate, run

SPEC = {
    "spec": "tradeoff-model/0.1",
    "id": "t",
    "variables": {
        "a": {"kind": "unknown", "dist": {"lognormal": {"p5": 1, "p95": 100}}},
        "c": {"kind": "assumption", "dist": {"uniform": {"min": 1, "max": 3}}},
        "k": {"kind": "design", "default": 2},
        "y": {"kind": "derived"},
    },
    "relations": {"y": {"expr": "a * c * k"}},
    "x-report": {
        "outputs": [{"id": "y", "label": "Y"}],
        "thresholds": [{"id": "y", "at": 20, "label": "Y>=20"}],
        "sensitivity_of": "y",
    },
    "x-scenarios": {
        "lo": {"label": "Low", "set": {}},
        "hi": {"label": "High", "set": {"k": 4}},
    },
}


def test_evaluate_rejects_unsafe():
    with pytest.raises(ValueError):
        evaluate("__import__('os').system('x')", {})
    with pytest.raises(ValueError):
        evaluate("a.b", {"a": 1})


def test_seeded_and_common_random_numbers():
    r1, r2 = run(SPEC, n=1000, seed=3), run(SPEC, n=1000, seed=3)
    assert r1.summary() == r2.summary()
    ratio = r1.samples["hi"]["y"] / r1.samples["lo"]["y"]
    assert ratio == pytest.approx(2.0)


def test_percentiles_match_distribution():
    r = run(SPEC, n=4000, seed=0)
    assert r.summary()["lo"]["y"]["p10"] < r.summary()["lo"]["y"]["p50"]
    assert 0 < r.shares()["lo"]["y >= 20"] < 1


def test_variance_shares_pick_wide_input():
    v = run(SPEC, n=4000, seed=0).variance_shares()["lo"]
    assert v["a"] > 0.8 > v["c"]


def test_markdown_and_package_import():
    md = run(SPEC, n=200, seed=0).to_markdown()
    assert "| Low |" in md and "Y>=20" in md
    assert callable(rh.run)


def test_cycle_detected():
    bad = dict(SPEC, relations={"y": {"expr": "z"}, "z": {"expr": "y"}})
    bad["variables"] = {**SPEC["variables"], "z": {"kind": "derived"}}
    with pytest.raises(ValueError, match="cyclic"):
        run(bad, n=10)


@pytest.mark.parametrize(
    "bad",
    [{"nope": 1}, {"y": 3}, {"k": {"dist": {"uniform": {"min": 1, "max": 2}}}}],
)
def test_bad_scenario_overrides(bad):
    spec = dict(SPEC, **{"x-scenarios": {"s": {"set": bad}}})
    with pytest.raises(ValueError, match="scenario 's'"):
        run(spec, n=10)


def test_scenario_dist_override_changes_distribution():
    sc = {"s": {"set": {"c": {"dist": {"uniform": {"min": 10, "max": 20}}}}}}
    r = run(dict(SPEC, **{"x-scenarios": {"base": {}, **sc}}), n=500, seed=1)
    assert r.samples["s"]["c"].min() >= 10 and r.samples["base"]["c"].max() <= 3


def test_beta_percentiles():
    from rh.tradeoff import from_uniform
    import numpy as np

    x = from_uniform(np.array([0.05, 0.95]), {"beta": {"p5": 0.1, "p95": 0.6}})
    assert x == pytest.approx([0.1, 0.6], abs=1e-4)


def test_constraints_feasibility():
    spec = dict(SPEC, constraints=[{"expr": "y <= 20", "label": "Budget"}])
    f = run(spec, n=1000, seed=0).feasibility()
    assert 0 < f["lo"]["Budget"] < 1 and f["lo"]["all"] == f["lo"]["Budget"]
    assert f["hi"]["Budget"] < f["lo"]["Budget"]
    assert "Budget" in run(spec, n=100).to_markdown()


def test_fn_relation():
    spec = dict(SPEC, relations={"y": {"fn": "m.f"}})
    r = run(spec, n=50, functions={"m.f": lambda a, c, k: a + c + k})
    assert (r.samples["lo"]["y"] == r.samples["lo"]["a"] + r.samples["lo"]["c"] + 2).all()
    with pytest.raises(ValueError, match="allow_import"):
        run(spec, n=10)
