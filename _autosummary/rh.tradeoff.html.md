# rh.tradeoff

Headless runner for a `tradeoff-model/0.1` spec.

Reads a spec (a dict, or a YAML/JSON path), evaluates its relations with a
whitelisted `ast` walker (never `eval`), draws ONE seeded Latin-hypercube
sample of uniforms for the `assumption` and `unknown` variables, maps it
through each variable’s `dist` (common random numbers across scenarios), and
reports per-output percentiles, threshold shares and first-order variance shares.

```pycon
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
```

Extensions beyond the 0.1 schema, both optional: `x-scenarios` (named
scenarios whose `set` overrides a variable’s `dist` or value) and
`x-report` (`outputs`, `thresholds`, `sensitivity_of`). A scenario’s
The spec’s `objectives` are reported as a Pareto front over the scenarios.
`set` maps a non-derived variable to a number (a design value or a point
value) or to `{dist: ...}` (only for `assumption`/`unknown` variables);
anything else is an error. Scenarios share one uniform sample, so differences
between them are never sampling noise. Without
`x-scenarios`, `presets` (design values only) are used, else one `base`
scenario. Needs numpy, scipy and PyYAML (the `tradeoff` extra of rh).

### Functions

| [`evaluate`](#rh.tradeoff.evaluate)(expr, env)                             | Evaluate a whitelisted arithmetic expression over numpy arrays (no `eval`).   |
|--------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------|
| [`from_uniform`](#rh.tradeoff.from_uniform)(u, dist)                           | Map uniforms in (0, 1) through one `dist` given by percentiles.               |
| [`load_spec`](#rh.tradeoff.load_spec)(spec)                                 | Return a spec dict from a dict, or a `.yaml`/`.yml`/`.json` path.             |
| [`render_markdown`](#rh.tradeoff.render_markdown)(result)                         | Markdown report: percentiles, thresholds, constraints, objectives, variance.  |
| [`run`](#rh.tradeoff.run)(spec[, n, seed, scenarios, functions, ...]) | Run a `tradeoff-model/0.1` spec headless and return a `TradeoffResult`.       |

### Classes

| [`TradeoffResult`](#rh.tradeoff.TradeoffResult)(spec, samples, n, seed, uncertain)   | Samples (`{scenario: {variable: array}}`) plus the spec and run settings.   |
|------------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------|

### *class* rh.tradeoff.TradeoffResult(spec, samples, n, seed, uncertain, labels=dict(), uniforms=dict())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Samples (`{scenario: {variable: array}}`) plus the spec and run settings.

#### feasibility()

`{scenario: {constraint label: share of cases satisfying it, "all": ...}}`.

Reads the spec’s `constraints` (`{expr, label}`, `expr` a comparison).

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

#### objectives(`*`, percentile=50)

`{scenario: {"values": {id: value}, "pareto": bool, "dominated_by": [...]}}`.

Reads the spec’s `objectives` (`[{maximize: id}, {minimize: id}]`). Each
scenario is summarised by the given percentile of every objective; it is on
the Pareto front unless another scenario is at least as good on all of them
and better on one. Values within a relative 1e-9 are ties (so rounding
noise around zero is not). A scenario with a NaN value is never on the
front.
`constraints` are not applied here (see [`feasibility()`](#rh.tradeoff.TradeoffResult.feasibility)). Empty when
the spec has no objectives.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

#### shares()

`{scenario: {"<id> >= <at>": share of cases clearing it}}`.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

#### summary(percentiles=(10, 50, 90))

`{scenario: {output: {p10: ..., p50: ..., p90: ...}}}`.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

#### variance_shares(output=None, `*`, n_bins=20)

First-order variance shares: `{scenario: {uncertain input: share}}`.

Share of the variance of the output (its log when it is positive
everywhere) explained by one input alone, as the variance of the
conditional mean over `n_bins` quantile bins of that input (a
first-order Sobol estimate; no linearity or product-form assumption).

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### rh.tradeoff.evaluate(expr, env)

Evaluate a whitelisted arithmetic expression over numpy arrays (no `eval`).

```pycon
>>> float(evaluate("max(x, 2) ^ 2 + 1", {"x": 3.0}))
10.0
>>> evaluate("__import__('os')", {})
Traceback (most recent call last):
...
ValueError: expression not allowed: ...
```

### rh.tradeoff.from_uniform(u, dist)

Map uniforms in (0, 1) through one `dist` given by percentiles.

Families: `lognormal` / `normal` / `beta` (`p5`, `p95`), `uniform` (`min`,
`max`). Add a family by extending `_FAMILIES`.

### rh.tradeoff.load_spec(spec)

Return a spec dict from a dict, or a `.yaml`/`.yml`/`.json` path.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### rh.tradeoff.render_markdown(result)

Markdown report: percentiles, thresholds, constraints, objectives, variance.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### rh.tradeoff.run(spec, n=5000, seed=0, `*`, scenarios=None, functions=None, allow_import=False)

Run a `tradeoff-model/0.1` spec headless and return a `TradeoffResult`.

One seeded Latin-hypercube matrix of uniforms is drawn once and re-mapped
through each scenario’s distributions, so scenarios share random numbers.
A relation is `{expr: ...}` or `{fn: "name"}`; the callable (whose argument
names are its inputs, and which must work on numpy arrays) comes from
`functions[name]`, or from the dotted path when `allow_import=True`.

* **Return type:**
  [`TradeoffResult`](#rh.tradeoff.TradeoffResult)
