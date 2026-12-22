# rh.tradeoff_queries

Queries over a `tradeoff-model/0.1` spec, beyond a plain run.

`solve` locks every input but one and finds the value of that one which gives a
target output (“what exposure gives 1 px of blur?”). `value_of_information`
says what learning an unknown, or running a pilot, is worth to the choice between
the scenarios (EVPI, EVPPI, EVSI, ENBS), from one shared sample.

```pycon
>>> spec = {
...     "variables": {
...         "x": {"kind": "design", "default": 1, "range": [0, 10]},
...         "y": {"kind": "derived"},
...     },
...     "relations": {"y": {"expr": "x * x"}},
... }
>>> [round(x, 6) for x in solve(spec, "y", 25, for_var="x", n=10)]
[5.0]
```

### Functions

| [`solve`](#rh.tradeoff_queries.solve)(spec, target, value, \*, for_var[, ...])     | Values of `for_var` at which the `percentile` of `target` equals `value`.   |
|-----------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------|
| [`value_of_information`](#rh.tradeoff_queries.value_of_information)(spec, \*[, net_benefit, ...]) | What information is worth to the choice between the spec's scenarios.       |

### rh.tradeoff_queries.solve(spec, target, value, `*`, for_var, over=None, scenario=None, percentile=50, n=5000, seed=0, grid_points=65, tol=1e-06, atol=0.0, functions=None, allow_import=False)

Values of `for_var` at which the `percentile` of `target` equals `value`.

The range searched is `over=(lo, hi)`, else the variable’s `range`; it is
gridded (logarithmically when the variable’s `scale` is `log`) and every
sign change is refined by bracketed root-finding. The solutions found come
back in increasing order; a flat stretch at the target that is wider than a
grid step gives its two ends. A sign change is a solution when the gap left
there is at most `tol` times the gap at the cell’s ends, so a jump over the
target is not one. A solution the target only touches, or two closer than a
grid step, can be missed (raise `grid_points`). A relation’s declared
`inverse` and the variable’s `step` are not used.

The target counts as reached on a stretch when it is within `atol`, or
1e-12 of `value`, of it; pass `atol` when a flat stretch carries rounding
error larger than that (always so for `value=0`). `atol` is meant for
rounding error only: a loose one makes grid points near a root count as on
the target, and they are returned in its place.

`scenario` names a scenario or preset whose `set` holds the other inputs;
without it they take their own `default` or `dist`. Raises `ValueError`
when no solution is found.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`float`](https://docs.python.org/3/builtins/functions.html#float)]

### rh.tradeoff_queries.value_of_information(spec, `*`, net_benefit=None, rates=None, bins=30, groups=None, n=5000, seed=0, functions=None, allow_import=False)

What information is worth to the choice between the spec’s scenarios.

Each scenario (or preset) is a design. `net_benefit` names the variable to
maximise, in one currency (minimised if the objectives say so); without it,
`x-report.net_benefit`, else the spec’s single objective. `constraints`
are not applied.

Returns `best` (the design to take now), `evpi` (the most any study is
worth), `evppi` (`{unknown: {value, flips, noise}}`), `pilots` and
`evppi_groups`: the same as `evppi` for each `groups` entry
(`{name: [unknowns]}`), the worth of learning its unknowns together.
`flips` is the share of cases where knowing it would change the choice.
Conditional means are averages over up to `bins` quantile bins of the
unknown (about 50 cases per bin or more; a heavily repeated value has a bin of
its own), so they are estimates. An effect confined to less than 1/`bins` of
the cases is averaged away (raise `bins` and `n` together). They lean
upward when designs nearly tie: `noise` is what the same estimate gives for
the values shuffled, and a `value` near it is indistinguishable from zero.

Several numbers known together (a group, or a pilot with several summaries)
share the cases: each gets `k`-th root of `n / 50` bins (at most `bins`)
for `k` of them, so the joint estimate coarsens quickly with `k`. Since
knowing them all is worth at least as much as knowing any one, the largest of
the joint estimate and each number’s own is reported; constant numbers are
ignored. It needs `n >= 50 * 2**k`. Heavily repeated values get extra cells.
Summaries that are strongly correlated lose much of their value this way: a
pilot should return the contrast that matters (say their difference).

A pilot with a `simulate` reference gets `evsi`: the function (looked up
like a `fn` relation) takes `rng` plus any variables it names, which must
be the same in every scenario, and returns its summary of the data: one number
per case (shape `(n,)`), or `k` of them (`(n, k)`) for a pilot that
informs several unknowns, which one number cannot carry. An
argument with a default that names no variable keeps its default. `enbs`
is `evsi` minus the pilot’s `cost`, priced by `rates` (net-benefit units
per unit of each resource). Both are `None` without a `cost`, or when a
rate is missing (`unpriced` names those resources).

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)
