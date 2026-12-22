"""Queries over a ``tradeoff-model/0.1`` spec that run it more than once.

``solve`` locks every input but one and finds the value of that one which gives a
target output ("what exposure gives 1 px of blur?").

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

from typing import Callable, Mapping, Sequence
from pathlib import Path

from rh.tradeoff import DFLT_N, DFLT_SEED, _np, _scenarios, load_spec, run

DFLT_GRID_POINTS = 65
DFLT_TOL = 1e-6
_SCENARIO = "_solve"
_BISECTIONS = 60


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
        # equal up to rounding, at whatever scale the target has
        return abs(g) <= 16 * np.finfo(float).eps * abs(value)

    def edge(outside: float, inside: float) -> float:
        """The end of a flat stretch, between a point off target and one on it."""
        for _ in range(_BISECTIONS):
            mid = (outside + inside) / 2
            outside, inside = (
                (outside, mid) if on_target(gap(mid)) else (mid, inside)
            )
        return inside

    def bracket(a: float, ga: float, b: float, gb: float):
        """``(a, ga, b, gb)`` with a sign change between finite gaps, or None."""
        if np.isfinite(ga) and np.isfinite(gb):
            return (a, ga, b, gb) if ga * gb < 0 else None
        if not np.isfinite(ga) and not np.isfinite(gb):
            return None
        good, g_good, bad = (a, ga, b) if np.isfinite(ga) else (b, gb, a)
        for _ in range(_BISECTIONS):  # close in on where the target stops existing
            mid = (good + bad) / 2
            g = gap(mid)
            if not np.isfinite(g):
                bad = mid
            elif g * g_good < 0:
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
            root = brentq(
                gap, a, b, xtol=np.finfo(float).tiny, maxiter=200, disp=False
            )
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
