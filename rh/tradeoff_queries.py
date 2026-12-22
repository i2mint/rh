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
    sign change is refined by bracketed root-finding. All solutions come back, in
    increasing order; a flat stretch at the target gives its two ends. ``tol`` is
    relative to ``max(1, abs(value))``. A crossing by a jump is not a solution, and
    two crossings closer than a grid step can be missed (raise ``grid_points``).

    ``scenario`` names a scenario or preset whose ``set`` holds the other inputs;
    without it they take their own ``default`` or ``dist``. Raises ``ValueError``
    when nothing in the range reaches the target.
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

    held: Mapping = {}
    if scenario is not None:
        scenarios = _scenarios(spec)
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

    grid = (np.geomspace if log else np.linspace)(lo, hi, grid_points)
    gaps = [gap(x) for x in grid]
    close = tol * max(1.0, abs(value))
    hit = [abs(g) <= close for g in gaps]
    roots = []
    for i, x in enumerate(grid):
        # ends of each run of grid points already on target
        if hit[i] and (i == 0 or not hit[i - 1] or i == len(grid) - 1 or not hit[i + 1]):
            roots.append(float(x))
        if i + 1 < len(grid) and not hit[i] and not hit[i + 1]:
            if gaps[i] * gaps[i + 1] < 0:
                root = brentq(gap, x, grid[i + 1])
                if abs(gap(root)) <= close:
                    roots.append(float(root))
    if not roots:
        finite = [g + value for g in gaps if np.isfinite(g)]
        seen = f"{min(finite):g} to {max(finite):g}" if finite else "no finite value"
        raise ValueError(
            f"no {for_var} in [{lo:g}, {hi:g}] gives p{percentile:g} of {target} = "
            f"{value:g}; on the grid it takes {seen}"
        )
    return roots
