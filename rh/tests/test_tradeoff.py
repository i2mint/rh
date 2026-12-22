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


GOALS = {
    "variables": {
        "x": {"kind": "design", "default": 1, "range": [0, 10]},
        "gain": {"kind": "derived"},
        "cost": {"kind": "derived"},
    },
    "relations": {"gain": {"expr": "min(x, 6)"}, "cost": {"expr": "x"}},
    "objectives": [{"maximize": "gain"}, {"minimize": "cost"}],
    "x-scenarios": {
        "cheap": {"set": {"x": 2}},
        "full": {"set": {"x": 6}},
        "over": {"label": "Over", "set": {"x": 8}},
        "twin": {"set": {"x": 6}},
    },
}


def test_objectives_pareto_front():
    front = run(GOALS, n=10).objectives()
    assert {k for k, v in front.items() if v["pareto"]} == {"cheap", "full", "twin"}
    assert front["over"]["dominated_by"] == ["full", "twin"]
    assert "dominated by full, twin" in run(GOALS, n=10).to_markdown()
    assert run(SPEC, n=10).objectives() == {}


def test_objectives_nan_is_not_on_front():
    spec = dict(GOALS, relations={"gain": {"expr": "log(x - 5)"}, "cost": {"expr": "x"}})
    front = run(spec, n=10).objectives()
    assert not front["cheap"]["pareto"] and front["cheap"]["dominated_by"] == []


@pytest.mark.parametrize("bad", [{"most": "gain"}, {"maximize": "nope"}, "gain"])
def test_bad_objective(bad):
    with pytest.raises(ValueError, match="objective"):
        run(dict(GOALS, objectives=[bad]), n=10).objectives()


def _solve_spec(expr, **x):
    var = {"kind": "design", "default": 1, "range": [-4, 4], **x}
    return {
        "variables": {"x": var, "y": {"kind": "derived"}},
        "relations": {"y": {"expr": expr}},
    }


def test_solve_all_roots_and_flat_stretch():
    from rh.tradeoff_queries import solve

    assert solve(_solve_spec("x * x"), "y", 2, for_var="x", n=10) == pytest.approx(
        [-(2**0.5), 2**0.5]
    )
    assert solve(_solve_spec("min(x, 2)"), "y", 2, for_var="x", n=10) == pytest.approx([2, 4])


def test_solve_log_scale_and_scenario():
    from rh.tradeoff_queries import solve

    spec = _solve_spec("x * 10", scale="log", range=[0.001, 1000])
    assert solve(spec, "y", 0.05, for_var="x", n=10) == pytest.approx([0.005])
    k = {"kind": "design", "default": 1}
    spec = _solve_spec("x * k")
    spec["variables"]["k"] = k
    spec["presets"] = {"double": {"k": 2}}
    assert solve(spec, "y", 3, for_var="x", scenario="double", n=10) == pytest.approx(
        [1.5]
    )


def test_solve_on_uncertain_percentile():
    from rh.tradeoff_queries import solve

    spec = dict(SPEC, variables={**SPEC["variables"]})
    spec["variables"]["k"] = {"kind": "design", "default": 2, "range": [0.1, 100]}
    (k,) = solve(spec, "y", 100, for_var="k", percentile=90, n=500)
    at_k = run(dict(spec, **{"x-scenarios": {"s": {"set": {"k": k}}}}), n=500)
    assert at_k.summary()["s"]["y"]["p90"] == pytest.approx(100)


@pytest.mark.parametrize(
    "kwargs, message",
    [
        ({"value": 100}, "found no x"),
        ({"value": 0.5, "expr": "floor(x)"}, "found no x"),
        ({"value": 1, "for_var": "y"}, "derived"),
        ({"value": 1, "over": (2, 1)}, "lo < hi"),
        ({"value": 1, "grid_points": 1}, "grid_points"),
        ({"value": float("nan")}, "finite"),
        ({"value": 1, "scenario": "nope"}, "unknown scenario"),
    ],
)
def test_solve_errors(kwargs, message):
    from rh.tradeoff_queries import solve

    spec = _solve_spec(kwargs.pop("expr", "x"))
    kwargs = {"for_var": "x", "n": 10, **kwargs}
    with pytest.raises(ValueError, match=message):
        solve(spec, "y", kwargs.pop("value"), **kwargs)


@pytest.mark.parametrize(
    "expr, value, over, roots",
    [
        ("x * 1e-7", 3e-7, (0, 10), [3]),
        ("x * 1e-3", 5e-7, (0, 1), [5e-4]),
        ("x * 1e-6", 0, (-4, 4), [0]),
        ("log(x)", -5, (0, 10), [2.718281828**-5]),
        ("1 / x", 100, (0, 10), [0.01]),
        ("sqrt(x - 1.01)", 0.1, (-4, 4), [1.02]),
        ("min(x, 2.03)", 2.03, (-4, 4), [2.03, 4]),
        ("max(min(x, 1), x - 0.3)", 1, (-4, 4), [1, 1.3]),
    ],
)
def test_solve_hard_cases(expr, value, over, roots):
    from rh.tradeoff_queries import solve

    found = solve(_solve_spec(expr), "y", value, for_var="x", over=over, n=10)
    assert found == pytest.approx(roots, rel=1e-6, abs=1e-12)


def test_solve_tiny_log_range():
    from rh.tradeoff_queries import solve

    spec = _solve_spec("(x * 1000000000) ^ 3", scale="log", range=[1e-10, 1e-7])
    (x,) = solve(spec, "y", 5, for_var="x", n=10)
    assert x == pytest.approx(5 ** (1 / 3) * 1e-9, rel=1e-6)


def test_solve_reaches_presets_beside_scenarios():
    from rh.tradeoff_queries import solve

    spec = _solve_spec("x * 2")
    spec.update({"presets": {"p": {}}, "x-scenarios": {"s": {"set": {}}}})
    assert solve(spec, "y", 2, for_var="x", scenario="p", n=10) == pytest.approx([1])


def test_objectives_rounding_ties_and_notes():
    spec = dict(
        GOALS,
        relations={"gain": {"expr": "(x + 0.2) - x"}, "cost": {"expr": "1"}},
        constraints=[{"expr": "x <= 1"}],
    )
    result = run(spec, n=10)
    assert all(row["pareto"] for row in result.objectives().values())
    assert "does not take the constraints" in result.to_markdown()


def test_objectives_percentile_over_uncertain_input():
    spec = dict(SPEC, objectives=[{"maximize": "y"}])
    result = run(spec, n=500)
    low, high = (result.objectives(percentile=p) for p in (10, 90))
    assert low["hi"]["values"]["y"] < high["hi"]["values"]["y"]
    assert not high["lo"]["pareto"]


# theta ~ N(0, 1); taking "b" earns theta, "a" earns nothing. EVPI = phi(0).
BET = {
    "variables": {
        "theta": {"kind": "unknown", "dist": {"normal": {"p5": -1.6449, "p95": 1.6449}}},
        "noise": {"kind": "unknown", "dist": {"uniform": {"min": 0, "max": 1}}},
        "take": {"kind": "design", "default": 0},
        "nb": {"kind": "derived"},
    },
    "relations": {"nb": {"expr": "take * theta"}},
    "objectives": [{"maximize": "nb"}],
    "presets": {"a": {"take": 0}, "b": {"take": 1}},
}


def _noisy_look(rng, theta):
    return theta + rng.standard_normal(len(theta))


def test_value_of_information_matches_closed_form():
    from rh.tradeoff_queries import value_of_information

    spec = dict(BET, pilots={"look": {"simulate": "look", "cost": {"h": 2}}})
    kw = dict(functions={"look": _noisy_look}, n=20000)
    out = value_of_information(spec, rates={"h": 0.1}, **kw)
    phi0 = 0.398942
    assert out["evpi"] == pytest.approx(phi0, abs=0.01)
    assert out["evppi"]["theta"]["value"] == pytest.approx(phi0, abs=0.01)
    assert out["evppi"]["theta"]["flips"] == pytest.approx(0.5, abs=0.02)
    assert out["evppi"]["noise"]["value"] < 0.01
    look = out["pilots"]["look"]
    assert look["evsi"] == pytest.approx(phi0 / 2**0.5, abs=0.015)
    assert look["enbs"] == pytest.approx(look["evsi"] - 0.2)
    unpriced = value_of_information(spec, **kw)["pilots"]["look"]
    assert unpriced["enbs"] is None and unpriced["unpriced"] == ["h"]


def test_value_of_information_minimize_picks_the_cheaper():
    from rh.tradeoff_queries import value_of_information

    spec = dict(BET, relations={"nb": {"expr": "take + 0 * theta"}})
    out = value_of_information(dict(spec, objectives=[{"minimize": "nb"}]), n=100)
    assert out["best"] == "a" and out["evpi"] == 0


@pytest.mark.parametrize(
    "change, message",
    [
        ({"presets": {"a": {"take": 0}}}, "two scenarios"),
        ({"objectives": []}, "net_benefit"),
        ({"x-report": {"net_benefit": "nope"}}, "unknown net_benefit"),
        ({"relations": {"nb": {"expr": "log(take * theta)"}}}, "not finite"),
        ({"pilots": {"p": {"simulate": "f"}}}, "allow_import"),
        ({"pilots": {"p": {"simulate": "g"}}}, "must return"),
    ],
)
def test_value_of_information_errors(change, message):
    from rh.tradeoff_queries import value_of_information

    with pytest.raises(ValueError, match=message):
        value_of_information(
            {**BET, **change}, n=50, functions={"g": lambda rng: 1.0}
        )
