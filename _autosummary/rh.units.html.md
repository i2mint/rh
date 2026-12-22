# rh.units

Unit warnings for a tradeoff spec’s `expr` relations, when Pint is installed.

The runner computes with bare numbers, so a relation that mixes dimensions, or
scales such as cm and mm, gives a wrong answer without a word. [`check_units()`](#rh.units.check_units)
warns about that ([`UnitWarning`](#rh.units.UnitWarning)) before the run. It needs the `units`
extra of `rh` and does nothing without it. To stop on a finding instead:

```default
warnings.filterwarnings("error", category=UnitWarning)
```

What is checked, per `expr` relation: sums, comparisons, `min`/`max`,
arguments of `exp` and trigonometry, and the result against the target’s
`unit`. Scale is checked only in a relation with no number in it.

Whatever cannot be told passes: a variable without a `unit` (or with one that is
unknown here), and anything multiplied or divided by a number, since the number
may carry a unit (`9.81 * m`, `t / 30`). `fn` relations, `constraints`,
offset units such as `degC`, `log`/`log10` (a fitted law such as
`20 * log10(d)` implies a reference) and powers with a varying exponent are
not looked at. `px` and `pixel` count as
pure numbers.

### Functions

| [`check_units`](#rh.units.check_units)(spec, order)   | Warn for each relation of `spec` whose units cannot be right.   |
|-----------------------------------------------------------------------------|-----------------------------------------------------------------|

### Exceptions

| [`UnitWarning`](#rh.units.UnitWarning)   | A relation whose declared units do not agree with each other.   |
|----------------------------------------------------------------|-----------------------------------------------------------------|

### *exception* rh.units.UnitWarning

Bases: [`UserWarning`](https://docs.python.org/3/builtins/exceptions.html#UserWarning)

A relation whose declared units do not agree with each other.

### rh.units.check_units(spec, order)

Warn for each relation of `spec` whose units cannot be right.

`order` lists the derived variables with each after those it reads.

* **Return type:**
  [`None`](https://docs.python.org/3/builtins/constants.html#None)
