"""Headless runner for a ``tradeoff-model/0.1`` spec.

Reads a spec (a dict, or a YAML/JSON path), evaluates its relations with a
whitelisted ``ast`` walker (never ``eval``), draws ONE seeded Latin-hypercube
sample of uniforms for the ``assumption`` and ``unknown`` variables, maps it
through each variable's ``dist`` (common random numbers across scenarios), and
reports per-output percentiles, threshold shares and first-order variance shares.

>>> spec = {
...     "spec": "tradeoff-model/0.1", "id": "demo",
...     "variables": {
...         "a": {"kind": "unknown", "dist": {"lognormal": {"p5": 1, "p95": 100}}},
...         "b": {"kind": "fact", "default": 2},
...         "y": {"kind": "derived"},
...     },
...     "relations": {"y": {"expr": "a * b"}},
...     "x-report": {"outputs": [{"id": "y"}], "thresholds": [{"id": "y", "at": 20}]},
... }
>>> result = run(spec, n=500, seed=1)
>>> sorted(result.summary()["base"]["y"]) == ['p10', 'p50', 'p90']
True

Extensions beyond the 0.1 schema, both optional: ``x-scenarios`` (named
scenarios whose ``set`` overrides a variable's ``dist`` or value) and
``x-report`` (``outputs``, ``thresholds``, ``sensitivity_of``). A scenario's
The spec's ``objectives`` are reported as a Pareto front over the scenarios.
``set`` maps a non-derived variable to a number (a design value or a point
value) or to ``{dist: ...}`` (only for ``assumption``/``unknown`` variables);
anything else is an error. Scenarios share one uniform sample, so differences
between them are never sampling noise. Without
``x-scenarios``, ``presets`` (design values only) are used, else one ``base``
scenario. Needs numpy, scipy and PyYAML (the ``tradeoff`` extra of rh).
"""

from __future__ import annotations

import ast
import functools
import json
import math
import operator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from rh.units import check_units

DFLT_N = 5000
DFLT_SEED = 0
DFLT_PERCENTILES = (10, 50, 90)
DFLT_N_BINS = 20
UNCERTAIN_KINDS = ("assumption", "unknown")

_BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
}
_CMP_OPS = {
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
}


def _np():
    try:
        import numpy as np
        from scipy.stats import norm, qmc
    except ImportError as e:  # pragma: no cover
        raise ImportError(
            "rh.tradeoff needs numpy, scipy and PyYAML: install the 'tradeoff' extra of rh"
        ) from e
    return np, norm, qmc


def _funcs() -> dict[str, Callable]:
    np, _, _ = _np()
    return {
        "min": np.minimum, "max": np.maximum, "sqrt": np.sqrt, "exp": np.exp,
        "log": np.log, "log10": np.log10, "abs": np.abs, "floor": np.floor,
        "ceil": np.ceil, "round": np.round, "sin": np.sin, "cos": np.cos,
        "tan": np.tan, "atan": np.arctan, "atan2": np.arctan2,
    }  # fmt: skip


_CONSTS = {"pi": math.pi}


def evaluate(expr: str, env: Mapping[str, Any]):
    """Evaluate a whitelisted arithmetic expression over numpy arrays (no ``eval``).

    >>> float(evaluate("max(x, 2) ^ 2 + 1", {"x": 3.0}))
    10.0
    >>> evaluate("__import__('os')", {})
    Traceback (most recent call last):
    ...
    ValueError: expression not allowed: ...
    """
    funcs = _funcs()

    def walk(node):
        if isinstance(node, ast.Expression):
            return walk(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.Name):
            if node.id in env:
                return env[node.id]
            if node.id in _CONSTS:
                return _CONSTS[node.id]
            raise ValueError(f"unknown symbol in expression: {node.id!r}")
        if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
            return _BIN_OPS[type(node.op)](walk(node.left), walk(node.right))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            v = walk(node.operand)
            return -v if isinstance(node.op, ast.USub) else v
        if (
            isinstance(node, ast.Compare)
            and len(node.ops) == 1
            and type(node.ops[0]) in _CMP_OPS
        ):
            return _CMP_OPS[type(node.ops[0])](
                walk(node.left), walk(node.comparators[0])
            )
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in funcs
            and not node.keywords
        ):
            return funcs[node.func.id](*[walk(a) for a in node.args])
        raise ValueError(f"expression not allowed: {ast.dump(node)}")

    return walk(ast.parse(expr.replace("^", "**"), mode="eval"))


def from_uniform(u, dist: Mapping[str, Mapping[str, float]]):
    """Map uniforms in (0, 1) through one ``dist`` given by percentiles.

    Families: ``lognormal`` / ``normal`` / ``beta`` (``p5``, ``p95``), ``uniform`` (``min``,
    ``max``). Add a family by extending ``_FAMILIES``.
    """
    ((family, params),) = dist.items()
    if family not in _FAMILIES:
        raise ValueError(
            f"unsupported distribution family {family!r}; supported: {sorted(_FAMILIES)}"
        )
    return _FAMILIES[family](u, params)


def _lognormal(u, p):
    np, norm, _ = _np()
    lo, hi = math.log(p["p5"]), math.log(p["p95"])
    return np.exp((lo + hi) / 2 + (hi - lo) / (2 * norm.ppf(0.95)) * norm.ppf(u))


def _normal(u, p):
    _, norm, _ = _np()
    return (p["p5"] + p["p95"]) / 2 + (p["p95"] - p["p5"]) / (
        2 * norm.ppf(0.95)
    ) * norm.ppf(u)


def _beta(u, p):
    """Beta on (0, 1) whose 5th and 95th percentiles are ``p5`` and ``p95``."""
    from scipy.stats import beta

    return beta.ppf(u, *_beta_shape(p["p5"], p["p95"]))


@functools.lru_cache
def _beta_shape(lo: float, hi: float) -> tuple[float, float]:
    np, _, _ = _np()
    from scipy.optimize import least_squares
    from scipy.stats import beta

    if not 0 < lo < hi < 1:
        raise ValueError(f"beta needs 0 < p5 < p95 < 1, got {lo}, {hi}")

    def resid(theta):
        a, b = np.exp(theta)
        return beta.ppf([0.05, 0.95], a, b) - [lo, hi]

    fit = least_squares(resid, x0=[0.0, 0.0])
    if np.max(np.abs(fit.fun)) > 1e-6:
        raise ValueError(f"could not fit a beta to p5={lo}, p95={hi}")
    return tuple(map(float, np.exp(fit.x)))


def _uniform(u, p):
    return p["min"] + (p["max"] - p["min"]) * u


_FAMILIES: dict[str, Callable] = {
    "lognormal": _lognormal, "normal": _normal, "uniform": _uniform, "beta": _beta,
}  # fmt: skip


def load_spec(spec: Mapping | str | Path) -> dict:
    """Return a spec dict from a dict, or a ``.yaml``/``.yml``/``.json`` path."""
    if isinstance(spec, Mapping):
        return dict(spec)
    path = Path(spec)
    text = path.read_text()
    if path.suffix == ".json":
        return json.loads(text)
    import yaml

    return yaml.safe_load(text)


def _scenarios(spec: Mapping) -> dict[str, dict]:
    if spec.get("x-scenarios"):
        return dict(spec["x-scenarios"])
    if spec.get("presets"):
        return {k: {"label": k, "set": v} for k, v in spec["presets"].items()}
    return {"base": {"label": "base", "set": {}}}


def _objectives(spec: Mapping) -> list[tuple[str, int]]:
    """``[(variable id, +1 to maximize or -1 to minimize)]`` from ``objectives``."""
    signs = {"maximize": 1, "minimize": -1}
    goals = []
    for goal in spec.get("objectives") or []:
        items = list(goal.items()) if isinstance(goal, Mapping) else []
        if len(items) != 1 or items[0][0] not in signs:
            raise ValueError(f"an objective is {{maximize|minimize: id}}, got {goal!r}")
        sense, name = items[0]
        if name not in spec["variables"]:
            raise ValueError(f"objective names unknown variable {name!r}")
        goals.append((name, signs[sense]))
    return goals


def _check_overrides(key, overrides, variables, columns) -> None:
    """Scenario ``set`` may only name non-derived variables; a ``dist`` override
    only an ``assumption``/``unknown`` one (the only kinds that are sampled)."""
    for name, val in overrides.items():
        if name not in variables:
            raise ValueError(f"scenario {key!r} sets unknown variable {name!r}")
        if variables[name].get("kind") == "derived":
            raise ValueError(f"scenario {key!r} sets derived variable {name!r}")
        if isinstance(val, Mapping) and "dist" in val and name not in columns:
            raise ValueError(
                f"scenario {key!r} gives {name!r} a dist, but its kind "
                f"{variables[name].get('kind')!r} is not assumption/unknown"
            )


def _resolve_fn(ref: str, functions: Mapping | None, allow_import: bool) -> Callable:
    """Find a ``fn`` relation's callable: ``functions[ref]``, else (only when
    ``allow_import``) the dotted import path. A spec is data, so importing
    code it names is opt-in."""
    if functions and ref in functions:
        return functions[ref]
    if not allow_import:
        raise ValueError(
            f"relation fn {ref!r} not in `functions`; pass it, or set allow_import=True "
            "to import the dotted path (runs code the spec names)"
        )
    import importlib

    module, _, attr = ref.rpartition(".")
    return getattr(importlib.import_module(module), attr)


def _inputs(rel: Mapping, fns: Mapping) -> set[str]:
    if "expr" in rel:
        tree = ast.parse(rel["expr"].replace("^", "**"), mode="eval")
        return {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    import inspect

    return set(inspect.signature(fns[rel["fn"]]).parameters)


def _order_relations(spec: Mapping, fns: Mapping) -> list[str]:
    """Targets in dependency order; raises on a cycle (the graph must be acyclic)."""
    rels = spec.get("relations", {})
    deps = {t: _inputs(r, fns) & set(rels) for t, r in rels.items()}
    order: list[str] = []
    done: set[str] = set()
    while len(order) < len(deps):
        ready = [t for t, d in deps.items() if t not in done and d <= done]
        if not ready:
            raise ValueError(f"relations are cyclic among: {sorted(set(deps) - done)}")
        order += ready
        done.update(ready)
    return order


@dataclass
class TradeoffResult:
    """Samples (``{scenario: {variable: array}}``) plus the spec and run settings."""

    spec: dict
    samples: dict
    n: int
    seed: int
    uncertain: list[str]
    labels: dict = field(default_factory=dict)
    uniforms: dict = field(default_factory=dict)  # the shared draw, per uncertain input

    @property
    def report(self) -> dict:
        rep = dict(self.spec.get("x-report") or {})
        if "outputs" not in rep:
            derived = [
                k
                for k, v in self.spec["variables"].items()
                if v.get("kind") == "derived"
            ]
            rep["outputs"] = [{"id": k} for k in derived]
        return rep

    def summary(self, percentiles: Sequence[float] = DFLT_PERCENTILES) -> dict:
        """``{scenario: {output: {p10: ..., p50: ..., p90: ...}}}``."""
        np, _, _ = _np()
        return {
            sc: {
                o["id"]: {
                    f"p{p:g}": float(np.percentile(env[o["id"]], p))
                    for p in percentiles
                }
                for o in self.report["outputs"]
            }
            for sc, env in self.samples.items()
        }

    def shares(self) -> dict:
        """``{scenario: {"<id> >= <at>": share of cases clearing it}}``."""
        np, _, _ = _np()
        return {
            sc: {
                f"{t['id']} >= {t['at']:g}": float(np.mean(env[t["id"]] >= t["at"]))
                for t in self.report.get("thresholds", [])
            }
            for sc, env in self.samples.items()
        }

    def feasibility(self) -> dict:
        """``{scenario: {constraint label: share of cases satisfying it, "all": ...}}``.

        Reads the spec's ``constraints`` (``{expr, label}``, ``expr`` a comparison).
        """
        np, _, _ = _np()
        cons = self.spec.get("constraints", [])
        out = {}
        for sc, env in self.samples.items():
            ok = {
                c.get("label", c["expr"]): np.asarray(
                    evaluate(c["expr"], env), dtype=bool
                )
                for c in cons
            }
            row = {k: float(v.mean()) for k, v in ok.items()}
            if ok:
                row["all"] = float(np.logical_and.reduce(list(ok.values())).mean())
            out[sc] = row
        return out

    def objectives(self, *, percentile: float = 50) -> dict:
        """``{scenario: {"values": {id: value}, "pareto": bool, "dominated_by": [...]}}``.

        Reads the spec's ``objectives`` (``[{maximize: id}, {minimize: id}]``). Each
        scenario is summarised by the given percentile of every objective; it is on
        the Pareto front unless another scenario is at least as good on all of them
        and better on one. Values within a relative 1e-9 are ties (so rounding
        noise around zero is not). A scenario with a NaN value is never on the
        front.
        ``constraints`` are not applied here (see :meth:`feasibility`). Empty when
        the spec has no objectives.
        """
        np, _, _ = _np()
        goals = _objectives(self.spec)
        if not goals:
            return {}
        values = {
            sc: {i: float(np.percentile(env[i], percentile)) for i, _ in goals}
            for sc, env in self.samples.items()
        }
        score = {sc: [sign * v[i] for i, sign in goals] for sc, v in values.items()}
        valid = [sc for sc, x in score.items() if not any(map(math.isnan, x))]

        def dominates(a, b):
            # differences at rounding level are ties
            pairs = [
                (x, y)
                for x, y in zip(score[a], score[b])
                if not math.isclose(x, y, rel_tol=1e-9)
            ]
            return bool(pairs) and all(x > y for x, y in pairs)

        out = {}
        for sc in score:
            by = [o for o in valid if sc in valid and dominates(o, sc)]
            out[sc] = {
                "values": values[sc],
                "pareto": sc in valid and not by,
                "dominated_by": by,
            }
        return out

    def variance_shares(
        self, output: str | None = None, *, n_bins: int = DFLT_N_BINS
    ) -> dict:
        """First-order variance shares: ``{scenario: {uncertain input: share}}``.

        Share of the variance of the output (its log when it is positive
        everywhere) explained by one input alone, as the variance of the
        conditional mean over ``n_bins`` quantile bins of that input (a
        first-order Sobol estimate; no linearity or product-form assumption).
        """
        np, _, _ = _np()
        output = (
            output
            or self.report.get("sensitivity_of")
            or self.report["outputs"][0]["id"]
        )
        out = {}
        for sc, env in self.samples.items():
            y = np.asarray(env[output], dtype=float)
            if np.all(y > 0):
                y = np.log(y)
            total = np.var(y)
            row = {}
            for name in self.uncertain:
                x = env[name]
                if total == 0 or np.std(x) == 0:
                    row[name] = 0.0
                    continue
                edges = np.quantile(x, np.linspace(0, 1, n_bins + 1)[1:-1])
                b = np.searchsorted(edges, x)
                ks = [k for k in range(n_bins) if (b == k).any()]
                means = np.array([y[b == k].mean() for k in ks])
                sizes = np.array([(b == k).sum() for k in ks])
                row[name] = float(
                    np.sum(sizes * (means - y.mean()) ** 2) / len(y) / total
                )
            out[sc] = row
        return out

    def to_markdown(self) -> str:
        return render_markdown(self)


def run(
    spec: Mapping | str | Path,
    n: int = DFLT_N,
    seed: int = DFLT_SEED,
    *,
    scenarios: Sequence[str] | None = None,
    functions: Mapping[str, Callable] | None = None,
    allow_import: bool = False,
) -> TradeoffResult:
    """Run a ``tradeoff-model/0.1`` spec headless and return a ``TradeoffResult``.

    One seeded Latin-hypercube matrix of uniforms is drawn once and re-mapped
    through each scenario's distributions, so scenarios share random numbers.
    A relation is ``{expr: ...}`` or ``{fn: "name"}``; the callable (whose argument
    names are its inputs, and which must work on numpy arrays) comes from
    ``functions[name]``, or from the dotted path when ``allow_import=True``.
    """
    np, _, qmc = _np()
    spec = load_spec(spec)
    variables = spec["variables"]
    uncertain = [k for k, v in variables.items() if v.get("kind") in UNCERTAIN_KINDS]
    columns = {k: i for i, k in enumerate(uncertain)}
    uniforms = (
        qmc.LatinHypercube(d=len(uncertain), seed=seed).random(n)
        if uncertain
        else np.empty((n, 0))
    )
    fns = {
        r["fn"]: _resolve_fn(r["fn"], functions, allow_import)
        for r in spec.get("relations", {}).values()
        if "fn" in r
    }
    order = _order_relations(spec, fns)
    check_units(spec, order)
    all_scenarios = _scenarios(spec)
    chosen = scenarios or list(all_scenarios)
    samples, labels = {}, {}
    for key in chosen:
        sc = all_scenarios[key]
        labels[key] = sc.get("label", key)
        overrides = sc.get("set", {})
        _check_overrides(key, overrides, variables, columns)
        env: dict = {}
        for name, var in variables.items():
            if var.get("kind") == "derived":
                continue
            val = overrides.get(name, var)
            if isinstance(val, Mapping) and "dist" in val:
                env[name] = from_uniform(uniforms[:, columns[name]], val["dist"])
            elif isinstance(val, Mapping) and "default" in val:
                env[name] = np.full(n, float(val["default"]))
            elif isinstance(val, (int, float)):
                env[name] = np.full(n, float(val))
            else:
                raise ValueError(
                    f"variable {name!r} has no dist, default or scenario value"
                )
        for target in order:
            rel = spec["relations"][target]
            if "expr" in rel:
                val = evaluate(rel["expr"], env)
            else:
                f = fns[rel["fn"]]
                import inspect

                val = f(**{a: env[a] for a in inspect.signature(f).parameters})
            env[target] = val * np.ones(n)
        samples[key] = env
    drawn = {k: uniforms[:, i] for k, i in columns.items()}
    return TradeoffResult(spec, samples, n, seed, uncertain, labels, drawn)


def _fmt(x: float) -> str:
    ax = abs(x)
    if ax != 0 and (ax < 0.01 or ax >= 1e6):
        return f"{x:.3g}"
    return f"{x:,.0f}" if ax >= 100 else f"{x:.3g}"


def render_markdown(result: TradeoffResult) -> str:
    """Markdown report: percentiles, thresholds, constraints, objectives, variance."""
    summ, shares, var = result.summary(), result.shares(), result.variance_shares()
    outs = result.report["outputs"]
    thr = list(next(iter(shares.values()), {}))
    pct = list(next(iter(next(iter(summ.values())).values())))
    lines = [
        f"Model `{result.spec.get('id', '?')}`, {result.n} simulated cases per "
        f"scenario, seed {result.seed}.",
        "",
        "| Scenario | "
        + " | ".join(f"{o.get('label', o['id'])} {' / '.join(pct)}" for o in outs)
        + " |",
        "|" + "---|" * (1 + len(outs)),
    ]
    for sc in summ:
        cells = [" / ".join(_fmt(summ[sc][o["id"]][p]) for p in pct) for o in outs]
        lines.append(f"| {result.labels[sc]} | " + " | ".join(cells) + " |")
    if thr:
        labels = {
            f"{t['id']} >= {t['at']:g}": t.get("label", f"{t['id']} >= {t['at']:g}")
            for t in result.report["thresholds"]
        }
        lines += ["", "Share of simulated cases clearing each threshold:", ""]
        lines += ["| Scenario | " + " | ".join(labels[t] for t in thr) + " |"]
        lines += ["|" + "---|" * (1 + len(thr))]
        for sc in shares:
            lines.append(
                f"| {result.labels[sc]} | "
                + " | ".join(f"{100 * shares[sc][t]:.0f}%" for t in thr)
                + " |"
            )
    feas = result.feasibility()
    cols = list(next(iter(feas.values()), {}))
    if cols:
        lines += ["", "Share of simulated cases satisfying each constraint:", ""]
        lines += ["| Scenario | " + " | ".join(cols) + " |"]
        lines += ["|" + "---|" * (1 + len(cols))]
        for sc in feas:
            lines.append(
                f"| {result.labels[sc]} | "
                + " | ".join(f"{100 * feas[sc][c]:.0f}%" for c in cols)
                + " |"
            )
    front = result.objectives()
    if front:
        goals = _objectives(result.spec)
        heads = [f"{'max' if s > 0 else 'min'} {i} (p50)" for i, s in goals]
        lines += ["", "Objectives by scenario, and the Pareto front:", ""]
        lines += ["| Scenario | " + " | ".join(heads) + " | Front |"]
        lines += ["|" + "---|" * (2 + len(heads))]
        for sc, row in front.items():
            cells = [_fmt(row["values"][i]) for i, _ in goals]
            by = ", ".join(result.labels[o] for o in row["dominated_by"])
            undefined = any(map(math.isnan, row["values"].values()))
            note = "undefined" if undefined else ("yes" if row["pareto"] else "")
            note = f"dominated by {by}" if by else note
            lines.append(
                f"| {result.labels[sc]} | " + " | ".join(cells) + f" | {note} |"
            )
        if result.spec.get("constraints"):
            lines += ["", "The front does not take the constraints into account."]
    if result.uncertain:
        target = result.report.get("sensitivity_of") or outs[0]["id"]
        lines += [
            "",
            f"Share of the variance of `{target}` explained by each uncertain input alone:",
            "",
        ]
        lines += ["| Scenario | " + " | ".join(result.uncertain) + " |"]
        lines += ["|" + "---|" * (1 + len(result.uncertain))]
        for sc in var:
            lines.append(
                f"| {result.labels[sc]} | "
                + " | ".join(f"{100 * var[sc][u]:.0f}%" for u in result.uncertain)
                + " |"
            )
    return "\n".join(lines) + "\n"
