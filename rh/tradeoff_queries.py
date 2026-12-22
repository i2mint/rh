"""Queries over a ``tradeoff-model/0.1`` spec, beyond a plain run.

``solve`` locks every input but one and finds the value of that one which gives a
target output ("what exposure gives 1 px of blur?"). ``value_of_information``
says what learning an unknown, or running a pilot, is worth to the choice between
the scenarios (EVPI, EVPPI, EVSI, ENBS), from one shared sample.

>>> spec = {
...     "variables": {
...         "x": {"kind": "design", "default": 1, "range": [0, 10]},
...         "y": {"kind": "derived"},
...     },
...     "relations": {"y": {"expr": "x * x"}},
... }
>>> [round(x, 6) for x in solve(spec, "y", 25, for_var="x", n=10)]
[5.0]
"""

from __future__ import annotations

import inspect
import zlib
from pathlib import Path
from typing import Callable, Mapping, Sequence

from rh.tradeoff import (
    DFLT_N,
    DFLT_SEED,
    _np,
    _objectives,
    _resolve_fn,
    _scenarios,
    load_spec,
    run,
)

DFLT_GRID_POINTS = 65
DFLT_TOL = 1e-6
_SCENARIO = "_solve"
_BISECTIONS = 60
DFLT_BINS = 30
_MIN_PER_BIN = 50
_ON_TARGET_RTOL = 1e-12


def solve(
    spec: Mapping | str | Path,
    target: str,
    value: float,
    *,
    for_var: str,
    over: Sequence[float] | None = None,
    scenario: str | None = None,
    percentile: float = 50,
    n: int = DFLT_N,
    seed: int = DFLT_SEED,
    grid_points: int = DFLT_GRID_POINTS,
    tol: float = DFLT_TOL,
    atol: float = 0.0,
    functions: Mapping[str, Callable] | None = None,
    allow_import: bool = False,
) -> list[float]:
    """Values of ``for_var`` at which the ``percentile`` of ``target`` equals ``value``.

    The range searched is ``over=(lo, hi)``, else the variable's ``range``; it is
    gridded (logarithmically when the variable's ``scale`` is ``log``) and every
    sign change is refined by bracketed root-finding. The solutions found come
    back in increasing order; a flat stretch at the target that is wider than a
    grid step gives its two ends. A sign change is a solution when the gap left
    there is at most ``tol`` times the gap at the cell's ends, so a jump over the
    target is not one. A solution the target only touches, or two closer than a
    grid step, can be missed (raise ``grid_points``). A relation's declared
    ``inverse`` and the variable's ``step`` are not used.

    The target counts as reached on a stretch when it is within ``atol``, or
    1e-12 of ``value``, of it; pass ``atol`` when a flat stretch carries rounding
    error larger than that (always so for ``value=0``). ``atol`` is meant for
    rounding error only: a loose one makes grid points near a root count as on
    the target, and they are returned in its place.

    ``scenario`` names a scenario or preset whose ``set`` holds the other inputs;
    without it they take their own ``default`` or ``dist``. Raises ``ValueError``
    when no solution is found.
    """
    np, _, _ = _np()
    from scipy.optimize import brentq

    spec = load_spec(spec)
    variables = spec["variables"]
    for name in (target, for_var):
        if name not in variables:
            raise ValueError(f"unknown variable {name!r}")
    if variables[target].get("kind") != "derived":
        raise ValueError(f"target {target!r} must be a derived variable")
    if variables[for_var].get("kind") == "derived":
        raise ValueError(f"cannot solve for derived variable {for_var!r}")
    bounds = over if over is not None else variables[for_var].get("range")
    if bounds is None:
        raise ValueError(f"{for_var!r} has no `range`; pass over=(lo, hi)")
    lo, hi = map(float, bounds)
    if not lo < hi:
        raise ValueError(f"need lo < hi, got {lo}, {hi}")
    log = variables[for_var].get("scale") == "log"
    if log and lo <= 0:
        raise ValueError(f"a log-scale range must be positive, got lo={lo}")
    if grid_points < 2:
        raise ValueError(f"need grid_points >= 2, got {grid_points}")
    if not np.isfinite(value):
        raise ValueError(f"value must be finite, got {value}")

    held: Mapping = {}
    if scenario is not None:
        presets = {k: {"set": v} for k, v in (spec.get("presets") or {}).items()}
        scenarios = {**presets, **_scenarios(spec)}
        if scenario not in scenarios:
            raise ValueError(
                f"unknown scenario {scenario!r}; known: {sorted(scenarios)}"
            )
        held = scenarios[scenario].get("set", {})

    def gap(x: float) -> float:
        probe = {"set": {**held, for_var: float(x)}}
        result = run(
            {**spec, "x-scenarios": {_SCENARIO: probe}},
            n=n,
            seed=seed,
            functions=functions,
            allow_import=allow_import,
        )
        return float(
            np.percentile(result.samples[_SCENARIO][target], percentile) - value
        )

    def on_target(g: float) -> bool:
        return abs(g) <= max(atol, _ON_TARGET_RTOL * abs(value))

    def edge(outside: float, inside: float) -> float:
        """The end of a flat stretch, between a point off target and one on it."""
        for _ in range(_BISECTIONS):
            mid = (outside + inside) / 2
            outside, inside = (outside, mid) if on_target(gap(mid)) else (mid, inside)
        return inside

    def bracket(a: float, ga: float, b: float, gb: float):
        """``(a, ga, b, gb)`` with a sign change between finite gaps, or None."""
        if np.isfinite(ga) and np.isfinite(gb):
            return (a, ga, b, gb) if np.sign(ga) * np.sign(gb) < 0 else None
        if not np.isfinite(ga) and not np.isfinite(gb):
            return None
        good, g_good, bad = (a, ga, b) if np.isfinite(ga) else (b, gb, a)
        for _ in range(_BISECTIONS):  # close in on where the target stops existing
            mid = (good + bad) / 2
            g = gap(mid)
            if not np.isfinite(g):
                bad = mid
            elif on_target(g):
                return mid, g, mid, g
            elif np.sign(g) != np.sign(g_good):
                if good < mid:
                    return good, g_good, mid, g
                return mid, g, good, g_good
            else:
                good, g_good = mid, g
        return None

    grid = (np.geomspace if log else np.linspace)(lo, hi, grid_points).tolist()
    gaps = [gap(x) for x in grid]
    hit = [on_target(g) for g in gaps]
    roots = []
    last = len(grid) - 1
    for i, x in enumerate(grid):
        if hit[i]:
            before, after = i > 0 and hit[i - 1], i < last and hit[i + 1]
            if not before:
                roots.append(edge(grid[i - 1], x) if i and after else x)
            elif not after:
                roots.append(edge(grid[i + 1], x) if i < last else x)
        elif i < last and not hit[i + 1]:
            cell = bracket(x, gaps[i], grid[i + 1], gaps[i + 1])
            if cell is None:
                continue
            a, ga, b, gb = cell
            if a == b:  # landed on the target while closing in
                roots.append(float(a))
                continue
            try:
                root = brentq(
                    gap, a, b, xtol=np.finfo(float).tiny, maxiter=200, disp=False
                )
            except ValueError:  # the target is undefined somewhere inside the cell
                continue
            left = abs(gap(root))
            if on_target(left) or left <= tol * max(abs(ga), abs(gb)):
                roots.append(float(root))
    if not roots:
        finite = [g + value for g in gaps if np.isfinite(g)]
        seen = f"{min(finite):g} to {max(finite):g}" if finite else "no finite value"
        raise ValueError(
            f"found no {for_var} in [{lo:g}, {hi:g}] giving p{percentile:g} of "
            f"{target} = {value:g}; on a grid of {grid_points} points it takes {seen}"
        )
    return roots


def value_of_information(
    spec: Mapping | str | Path,
    *,
    net_benefit: str | None = None,
    rates: Mapping[str, float] | None = None,
    bins: int = DFLT_BINS,
    groups: Mapping[str, Sequence[str]] | None = None,
    n: int = DFLT_N,
    seed: int = DFLT_SEED,
    functions: Mapping[str, Callable] | None = None,
    allow_import: bool = False,
) -> dict:
    """What information is worth to the choice between the spec's scenarios.

    Each scenario (or preset) is a design. ``net_benefit`` names the variable to
    maximise, in one currency (minimised if the objectives say so); without it,
    ``x-report.net_benefit``, else the spec's single objective. ``constraints``
    are not applied.

    Returns ``best`` (the design to take now), ``evpi`` (the most any study is
    worth), ``evppi`` (``{unknown: {value, flips, noise}}``), ``pilots`` and
    ``evppi_groups``: the same as ``evppi`` for each ``groups`` entry
    (``{name: [unknowns]}``), the worth of learning its unknowns together.
    ``flips`` is the share of cases where knowing it would change the choice.
    Conditional means are averages over up to ``bins`` quantile bins of the
    unknown (about 50 cases per bin or more; a heavily repeated value has a bin of
    its own), so they are estimates. An effect confined to less than 1/``bins`` of
    the cases is averaged away (raise ``bins`` and ``n`` together). They lean
    upward when designs nearly tie: ``noise`` is what the same estimate gives for
    the values shuffled, and a ``value`` near it is indistinguishable from zero.

    Several numbers known together (a group, or a pilot with several summaries)
    share the cases: each gets ``k``-th root of ``n / 50`` bins (at most ``bins``)
    for ``k`` of them, so the joint estimate coarsens quickly with ``k``. Since
    knowing them all is worth at least as much as knowing any one, the largest of
    the joint estimate and each number's own is reported; constant numbers are
    ignored. It needs ``n >= 50 * 2**k``. Heavily repeated values get extra cells.
    Summaries that are strongly correlated lose much of their value this way: a
    pilot should return the contrast that matters (say their difference).

    A pilot with a ``simulate`` reference gets ``evsi``: the function (looked up
    like a ``fn`` relation) takes ``rng`` plus any variables it names, which must
    be the same in every scenario, and returns its summary of the data: one number
    per case (shape ``(n,)``), or ``k`` of them (``(n, k)``) for a pilot that
    informs several unknowns, which one number cannot carry. An
    argument with a default that names no variable keeps its default. ``enbs``
    is ``evsi`` minus the pilot's ``cost``, priced by ``rates`` (net-benefit units
    per unit of each resource). Both are ``None`` without a ``cost``, or when a
    rate is missing (``unpriced`` names those resources).
    """
    np, _, _ = _np()
    spec = load_spec(spec)
    if bins < 2:
        raise ValueError(f"need bins >= 2, got {bins}")
    result = run(spec, n=n, seed=seed, functions=functions, allow_import=allow_import)
    if len(result.samples) < 2:
        raise ValueError("a decision needs at least two scenarios or presets")
    name, sign = _net_benefit(spec, net_benefit)
    nb = np.column_stack([sign * env[name] for env in result.samples.values()])
    if not np.isfinite(nb).all():
        raise ValueError(f"net benefit {name!r} is not finite in every case")
    means = nb.mean(axis=0)
    best = int(means.argmax())

    def cells_of(x, n_bins):
        """A cell number for each case: quantile bins of one column ``x``."""
        edges = np.unique(np.quantile(x, np.linspace(0, 1, n_bins + 1)[1:-1]))
        _, value_of, counts = np.unique(x, return_inverse=True, return_counts=True)
        atom = counts[value_of] * n_bins >= len(x)  # a heavy repeat is its own bin
        return (
            value_of if len(counts) <= n_bins else 2 * np.searchsorted(edges, x) + atom
        )

    def bins_for(k):
        """Bins per column when ``k`` columns are conditioned on together."""
        room = n // _MIN_PER_BIN
        if k > 1 and 2**k > room:
            raise ValueError(
                f"{k} numbers known together need n >= {_MIN_PER_BIN * 2**k}, got {n}"
            )
        return max(2, min(bins, int(room ** (1 / k) + 1e-9)))

    def regress(x):
        """``E[net benefit | x]`` for each case and design; ``x`` is ``(n, k)``."""
        n_bins = bins_for(x.shape[1])
        cells = np.column_stack([cells_of(column, n_bins) for column in x.T])
        _, which = np.unique(cells, axis=0, return_inverse=True)
        which = which.ravel()  # its shape with `axis` differs between numpy versions
        sums = np.zeros((which.max() + 1, nb.shape[1]))
        np.add.at(sums, which, nb)
        return (sums / np.bincount(which)[:, None])[which]

    def worth(x, rng):
        """``{value, flips, noise}`` of knowing ``x``: ``(n,)``, or ``(n, k)``."""
        x = x.reshape(n, -1)
        x = x[:, x.min(axis=0) < x.max(axis=0)]  # a constant tells nothing
        if x.shape[1] == 0:
            return {"value": 0.0, "flips": 0.0, "noise": 0.0}
        columns = [x[:, [i]] for i in range(x.shape[1])] if x.shape[1] > 1 else []
        return max((fit(part, rng) for part in [x, *columns]), key=lambda f: f["value"])

    def fit(x, rng):
        """``{value, flips, noise}`` from conditioning on the columns of ``x``."""

        def value(fitted):
            return max(0.0, float(fitted.max(axis=1).mean() - means.max()))

        fitted = regress(x)
        return {
            "value": value(fitted),
            # a tie with the current best is not a change of choice
            "flips": float(
                np.mean(fitted.max(axis=1) > fitted[:, best] + 1e-9 * np.abs(nb).max())
            ),
            "noise": value(regress(rng.permutation(x))),
        }

    def stream(key):  # its own draws per use, apart from the sample's
        return np.random.default_rng([seed, zlib.crc32(key.encode())])

    evppi = {
        u: worth(result.uniforms[u], stream(f"evppi:{u}")) for u in result.uncertain
    }

    evppi_groups = {}
    if groups is not None and not isinstance(groups, Mapping):
        raise ValueError("groups must be {name: [unknowns]}")
    for key, members in (groups or {}).items():
        listed = isinstance(members, (list, tuple, set))
        names = list(dict.fromkeys(members)) if listed else []
        unknown = sorted(set(names) - set(result.uncertain))
        if not names or unknown:
            raise ValueError(
                f"group {key!r} must list uncertain variables"
                + (f"; not uncertain: {unknown}" if unknown else "")
            )
        x = np.column_stack([result.uniforms[u] for u in names])
        evppi_groups[key] = worth(x, stream(f"group:{key}"))

    envs = list(result.samples.values())
    pilots = {}
    for key, pilot in (spec.get("pilots") or {}).items():
        if "simulate" not in pilot:
            continue
        try:
            simulate = _resolve_fn(pilot["simulate"], functions, allow_import)
        except ValueError as e:
            raise ValueError(f"pilot {key!r}: {e}") from e
        parameters = inspect.signature(simulate).parameters
        if "rng" not in parameters:
            raise ValueError(f"pilot {key!r} simulate must take an `rng` argument")
        wanted = [
            a
            for a, p in parameters.items()
            # a defaulted argument that is no variable is the function's own setting
            if a != "rng" and (a in envs[0] or p.default is p.empty)
        ]
        missing = sorted(set(wanted) - set(envs[0]))
        if missing:
            raise ValueError(f"pilot {key!r} simulate asks for unknown {missing}")
        differ = [
            a
            for a in wanted
            if any(not np.array_equal(envs[0][a], env[a]) for env in envs[1:])
        ]
        if differ:
            raise ValueError(
                f"pilot {key!r} simulate reads {differ}, which differ between "
                "scenarios; a pilot's data cannot depend on the choice"
            )
        rng = stream(f"pilot:{key}")
        data = np.asarray(
            simulate(rng=rng, **{a: envs[0][a].copy() for a in wanted}), dtype=float
        )
        shaped = data.ndim in (1, 2) and data.shape[0] == n and data.size > 0
        if not shaped or not np.isfinite(data).all():
            raise ValueError(
                f"pilot {key!r} simulate must return finite numbers of shape "
                f"({n},) or ({n}, k), got shape {data.shape}"
            )
        found = worth(data, rng)
        cost = pilot.get("cost")
        unpriced = sorted(set(cost or {}) - set(rates or {}))
        price = None
        if cost is not None and not unpriced:
            price = float(sum(rates[r] * a for r, a in cost.items()))
        pilots[key] = {
            "evsi": found["value"],
            "flips": found["flips"],
            "noise": found["noise"],
            "cost": price,
            "enbs": None if price is None else found["value"] - price,
            "unpriced": unpriced,
        }
    return {
        "net_benefit": name,
        "best": list(result.samples)[best],
        "evpi": max(0.0, float(nb.max(axis=1).mean() - means[best])),
        "evppi": evppi,
        "evppi_groups": evppi_groups,
        "pilots": pilots,
    }


def _net_benefit(spec: Mapping, name: str | None) -> tuple[str, int]:
    """``(variable, sign)`` to maximise."""
    goals = _objectives(spec)
    name = name or (spec.get("x-report") or {}).get("net_benefit")
    if name is None:
        if len(goals) != 1:
            raise ValueError(
                "pass net_benefit=, or set x-report.net_benefit or a single objective"
            )
        name = goals[0][0]
    if name not in spec["variables"]:
        raise ValueError(f"unknown net_benefit variable {name!r}")
    return name, dict(goals).get(name, 1)
