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
    irrelevant = out["evppi"]["noise"]
    assert irrelevant["value"] < irrelevant["noise"] + 0.01 < 0.04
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
        ({"pilots": {"p": {"simulate": "no_rng"}}}, "`rng`"),
        ({"pilots": {"p": {"simulate": "wants"}}}, "asks for unknown"),
        ({"pilots": {"p": {"simulate": "nan"}}}, "finite"),
        ({"pilots": {"p": {"simulate": "reads_nb"}}}, "differ between"),
    ],
)
def test_value_of_information_errors(change, message):
    from rh.tradeoff_queries import value_of_information

    with pytest.raises(ValueError, match=message):
        functions = {
            "g": lambda rng: 1.0,
            "no_rng": lambda theta: theta,
            "wants": lambda rng, nope: nope,
            "nan": lambda rng, theta: theta * float("nan"),
            "reads_nb": lambda rng, nb: nb,
        }
        value_of_information({**BET, **change}, n=50, functions=functions)


def _bet(relation, theta, **extra):
    variables = {
        **BET["variables"],
        "theta": {"kind": "unknown", "dist": theta},
        "noise": {"kind": "unknown", "dist": {"normal": {"p5": -8.22, "p95": 8.22}}},
    }
    return {**BET, "variables": variables, "relations": {"nb": {"expr": relation}}, **extra}


@pytest.mark.parametrize(
    "relation, theta",
    [
        ("take * (theta - 1 + noise)", {"lognormal": {"p5": 0.01, "p95": 10}}),
        ("take * (floor(theta + 0.1) * 10 - 1.5 + noise)", {"uniform": {"min": 0, "max": 1}}),
    ],
)
def test_evppi_holds_for_skewed_and_step_inputs(relation, theta):
    import numpy as np
    from rh.tradeoff_queries import value_of_information

    spec = _bet(relation, theta)
    truth_from = run(dict(spec, relations={"nb": {"expr": relation.replace("+ noise", "")}}), n=200000)
    given = truth_from.samples["b"]["nb"]  # E[nb | theta]: the noise has mean zero
    truth = np.maximum(given, 0).mean() - max(given.mean(), 0)
    out = value_of_information(spec, n=20000)
    assert out["evppi"]["theta"]["value"] == pytest.approx(truth, rel=0.08)
    assert out["evppi"]["theta"]["value"] < out["evpi"]


def test_flips_are_counted_against_the_best_design():
    from rh.tradeoff_queries import value_of_information

    spec = dict(BET, relations={"nb": {"expr": "take * (theta + 1)"}})
    out = value_of_information(spec, n=20000)
    assert out["best"] == "b"
    assert out["evppi"]["theta"]["flips"] == pytest.approx(0.159, abs=0.04)
    assert out["evppi"]["noise"]["value"] <= out["evppi"]["noise"]["noise"] + 0.01


def test_yes_no_pilot_and_free_of_order():
    from rh.tradeoff_queries import value_of_information

    def sign(rng, theta):
        return (theta > 0).astype(float)

    look = {"simulate": "sign"}
    one = value_of_information(
        dict(BET, pilots={"p": look}), functions={"sign": sign}, n=20000
    )["pilots"]["p"]
    two = value_of_information(
        dict(BET, pilots={"q": look, "p": look}), functions={"sign": sign}, n=20000
    )["pilots"]["p"]
    assert one == two and one["evsi"] == pytest.approx(0.398942, abs=0.01)
    assert one["cost"] is None and one["enbs"] is None


def test_net_benefit_keeps_the_objective_direction():
    from rh.tradeoff_queries import value_of_information

    spec = dict(BET, relations={"nb": {"expr": "take"}}, objectives=[{"minimize": "nb"}])
    assert value_of_information(spec, net_benefit="nb", n=100)["best"] == "a"


@pytest.mark.parametrize(
    "expr, value, over, roots",
    [
        ("1 / x", 2, (0, 64), [0.5]),
        ("log(x)", 0, (0, 128), [1]),
        ("x * 1e-170", 3e-170, (0, 10), [3]),
        ("min(x, 2.03) + 1000 - 1000", 2.03, (-4, 4), [2.03, 4]),
        ("(x - 3.03) / sqrt(abs(x - 3.03) - 0.01) * (x - 7)", 0, (0, 10), [7]),
    ],
)
def test_solve_second_review_cases(expr, value, over, roots):
    from rh.tradeoff_queries import solve

    found = solve(_solve_spec(expr), "y", value, for_var="x", over=over, n=10)
    assert found == pytest.approx(roots, rel=1e-6)


def test_solve_atol_and_scenario_over_preset():
    from rh.tradeoff_queries import solve

    spec = _solve_spec("(x + 0.2) - x - 0.2")
    assert solve(spec, "y", 0, for_var="x", atol=1e-9, n=10) == [-4, 4]
    spec = _solve_spec("x * k")
    spec["variables"]["k"] = {"kind": "design", "default": 1}
    spec.update({"presets": {"s": {"k": 2}}, "x-scenarios": {"s": {"set": {"k": 4}}}})
    assert solve(spec, "y", 2, for_var="x", scenario="s", n=10) == pytest.approx([0.5])


@pytest.mark.parametrize("coded", [lambda ok: ok, lambda ok: 1 - ok])
def test_a_rare_outcome_pilot_is_worth_the_same_however_coded(coded):
    from rh.tradeoff_queries import value_of_information

    spec = dict(
        BET,
        variables={
            **BET["variables"],
            "theta": {"kind": "unknown", "dist": {"uniform": {"min": 0, "max": 1}}},
        },
        relations={"nb": {"expr": "take * (1 - 100 * (theta < 0.02))"}},
        pilots={"p": {"simulate": "test"}},
    )
    out = value_of_information(
        spec, functions={"test": lambda rng, theta: coded((theta >= 0.02) * 1.0)}
    )
    assert out["pilots"]["p"]["evsi"] == pytest.approx(out["evpi"])


def test_a_tie_is_not_a_flip():
    from rh.tradeoff_queries import value_of_information

    spec = dict(BET, relations={"nb": {"expr": "take * max(theta, 0)"}})
    out = value_of_information(spec)
    assert out["best"] == "b" and out["evppi"]["theta"]["flips"] == 0


def test_pilot_settings_and_in_place_changes():
    from rh.tradeoff_queries import value_of_information

    def shifted(rng, theta, shift=1.0):
        theta += shift
        return theta

    look = {"simulate": "f"}
    spec = dict(BET, pilots={"a": look, "b": look})
    pilots = value_of_information(spec, functions={"f": shifted})["pilots"]
    assert pilots["a"]["evsi"] == pilots["b"]["evsi"] > 0.35

    def defaulted(rng, theta=None):
        return theta

    spec = dict(BET, pilots={"a": {"simulate": "f"}})
    out = value_of_information(spec, functions={"f": defaulted})
    assert out["pilots"]["a"]["evsi"] > 0.35


def test_evpi_of_an_option_never_worse_is_not_negative():
    from rh.tradeoff_queries import value_of_information

    spec = dict(BET, relations={"nb": {"expr": "take * max(theta, 0)"}})
    # seeds where the unclamped difference rounds below zero
    assert all(
        value_of_information(spec, n=20000, seed=s)["evpi"] >= 0 for s in range(4)
    )


# "b" earns the product of two N(0, 1) unknowns: either alone is worth nothing,
# both together E[max(xy, 0)] = 1 / pi.
def _product_bet(**extra):
    spec = _bet("take * theta * noise", {"normal": {"p5": -1.6449, "p95": 1.6449}})
    spec["variables"]["noise"] = dict(spec["variables"]["theta"])
    return dict(spec, **extra)


def test_grouped_evppi_values_what_neither_unknown_is_worth_alone():
    import numpy as np
    from rh.tradeoff_queries import value_of_information

    out = value_of_information(
        _product_bet(), groups={"both": ["theta", "noise", "theta"]}, n=20000
    )
    both = out["evppi_groups"]["both"]
    assert both["value"] == pytest.approx(1 / np.pi, rel=0.08)
    assert both["noise"] < both["value"] / 4  # 196 cells, a higher floor
    for one in out["evppi"].values():
        assert one["value"] < 0.03


def test_a_pilot_that_informs_two_unknowns_is_valued_through_both():
    import numpy as np
    from rh.tradeoff_queries import value_of_information

    def look(rng, theta, noise):
        return np.column_stack([theta, noise])

    def product_only(rng, theta, noise):
        return theta * noise

    spec = _product_bet(pilots={"two": {"simulate": "two"}, "one": {"simulate": "one"}})
    pilots = value_of_information(
        spec, functions={"two": look, "one": product_only}, n=20000
    )["pilots"]
    assert pilots["two"]["evsi"] == pytest.approx(1 / np.pi, rel=0.08)
    assert pilots["one"]["evsi"] == pytest.approx(1 / np.pi, rel=0.08)


@pytest.mark.parametrize(
    "groups, n, message",
    [
        ({"g": []}, 100, "must list uncertain"),
        ({"g": "theta"}, 100, "must list uncertain"),
        ({"g": 3}, 100, "must list uncertain"),
        (["theta"], 100, "groups must be"),
        ({"g": ["theta", "take"]}, 100, r"not uncertain: \['take'\]"),
        ({"g": ["theta", "noise"]}, 100, "need n >= 200"),
    ],
)
def test_grouped_evppi_errors(groups, n, message):
    from rh.tradeoff_queries import value_of_information

    with pytest.raises(ValueError, match=message):
        value_of_information(BET, groups=groups, n=n)


def test_summaries_that_tell_nothing_do_not_hide_the_one_that_does():
    import numpy as np
    from rh.tradeoff_queries import value_of_information

    def padded(rng, theta):  # joint bins would be 4 per column, too coarse here
        return np.column_stack([theta, rng.random(len(theta)), rng.random(len(theta))])

    def constants(rng, theta):
        return np.column_stack([theta, np.ones(len(theta)), np.zeros(len(theta))])

    def nothing(rng, theta):
        return np.ones((len(theta), 2))

    spec = dict(
        BET,
        relations={"nb": {"expr": "take * (theta - 1.5)"}},
        pilots={k: {"simulate": k} for k in ("padded", "constants", "nothing")},
    )
    out = value_of_information(
        spec,
        functions={"padded": padded, "constants": constants, "nothing": nothing},
    )
    alone = out["evppi"]["theta"]["value"]
    assert alone > 0.02
    assert out["pilots"]["padded"]["evsi"] >= alone * 0.9
    assert out["pilots"]["constants"]["evsi"] == pytest.approx(alone)
    assert out["pilots"]["nothing"]["evsi"] == 0
