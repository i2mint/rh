> built 2026-12-23 12:39 UTC from d17d9c7 (master) · rh 0.0.22. Details: build_info.json

# index.html.md

# RH - Reactive Html Framework

Transform variable relationships into interactive web applications with real-time updates.

## Quick Start

```python
from rh import MeshBuilder

# Define relationships between variables
mesh_spec = {
    "temp_fahrenheit": ["temp_celsius"],
    "temp_kelvin": ["temp_celsius"],
}

# Define how to compute each relationship
functions_spec = {
    "temp_fahrenheit": "return temp_celsius * 9/5 + 32;",
    "temp_kelvin": "return temp_celsius + 273.15;",
}

# Set initial values
initial_values = {
    "temp_celsius": 20.0
}

# Create and build the app
builder = MeshBuilder(mesh_spec, functions_spec, initial_values)
app_path = builder.build_app(title="Temperature Converter")

# Serve it locally
builder.serve(port=8080)
```

## Features

- **Bidirectional Dependencies**: Variables can depend on each other cyclically
- **Real-time Updates**: Changes propagate instantly through the mesh
- **Convention over Configuration**: Smart defaults based on variable names
- **Type Inference**: Automatic UI widget selection from initial values
- **Zero External Dependencies**: Works with Python stdlib only

## UI Conventions

Variable names automatically determine UI behavior:

```python
initial_values = {
    "slider_opacity": 50,        # → Range slider (0-100)
    "readonly_result": 0,        # → Read-only display
    "hidden_internal": 10,       # → Hidden field
    "color_theme": "#ff0000",    # → Color picker
    "date_created": "2023-01-01" # → Date input
}
```

## Advanced Example

```python
# Physics calculator with custom field overrides
mesh_spec = {
    "kinetic_energy": ["mass", "velocity"],
    "momentum": ["mass", "velocity"],
    "total_energy": ["kinetic_energy", "potential_energy"]
}

functions_spec = {
    "kinetic_energy": "return 0.5 * mass * velocity * velocity;",
    "momentum": "return mass * velocity;",
    "total_energy": "return kinetic_energy + potential_energy;"
}

field_overrides = {
    "mass": {
        "title": "Mass (kg)",
        "minimum": 0.1,
        "maximum": 1000,
        "ui:help": "Object mass in kilograms"
    }
}

builder = MeshBuilder(mesh_spec, functions_spec, 
                     initial_values={"mass": 10, "velocity": 5, "potential_energy": 100},
                     field_overrides=field_overrides)
```

## Testing

Run the test suite:

```bash
# Run pytest discovery from the project root (recommended)
python -m pytest
```

## Demo

Try the examples:

```bash
python demo.py      # Multiple example apps
python example.py   # Simple temperature converter with server
python persistent_apps_example.py  # Shows app directory management
```

## App Directory Management

RH automatically manages app storage for persistent applications:

### Default Behavior

```python
builder = MeshBuilder(mesh_spec, functions_spec, initial_values)

# App name inferred from title, stored in RH_APP_FOLDER
app_path = builder.build_app(title="Temperature Converter")
# Creates: ~/.rh/apps/temperature_converter/index.html

# Explicit app name
app_path = builder.build_app(title="My App", app_name="custom_name")
# Creates: ~/.rh/apps/custom_name/index.html
```

### Directory Configuration

```python
from rh.util import RH_APP_FOLDER, get_app_directory

# Check current app folder location
print(f"Apps stored in: {RH_APP_FOLDER}")

# Get path for specific app
app_dir = get_app_directory("my_calculator")
```

### Environment Variables

Control where RH stores apps by setting environment variables:

```bash
# Custom app folder location
export RH_APP_FOLDER="/path/to/my/apps"

# Custom local data folder (apps will be in $RH_LOCAL_DATA_FOLDER/apps)
export RH_LOCAL_DATA_FOLDER="/path/to/my/data"
```

### Manual Directory Control

For full control over output location:

```python
builder = MeshBuilder(mesh_spec, functions_spec, initial_values)
builder.output_dir = "/path/to/specific/location"
app_path = builder.build_app(title="My App")
```

## Design & Philosophy

This section communicates the design principles and architectural decisions that guide the development of RH, helping both users understand the framework’s approach and contributors align with the project’s vision. **Contributors are welcome!!!**

### Core Design Principles

**🧩 Declarative over Imperative**

- Users describe *what* relationships exist between variables, not *how* to update the UI
- The framework handles the complex orchestration of updates, event handling, and DOM manipulation
- Mental model: “I have variables that relate to each other” → “I get a working interactive app”

**🔄 Convention over Configuration**

- Smart defaults based on naming patterns (`slider_*`, `readonly_*`, `hidden_*`)
- Type inference from initial values (float → number input, bool → checkbox)
- Zero-config working apps, with escape hatches for customization when needed

**⚡ Functional Programming & Immutability**

- Pure functions with no side effects in core logic
- Immutable configuration objects generated once and used everywhere
- Predictable behavior through referential transparency
- Data transformations rather than object mutations

### Architectural Decisions

**📐 Clean Architecture**

```default
┌─────────────────┐
│   MeshBuilder   │  ← Facade/Interface Layer
│    (Facade)     │
├─────────────────┤
│ Generators      │  ← Application Logic
│ • HTML          │
│ • RJSF Schema   │
├─────────────────┤
│ Core Logic      │  ← Business Logic
│ • Type Inference│
│ • Propagation   │
│ • Validation    │
├─────────────────┤
│ Infrastructure  │  ← Framework/Tools
│ • HTTP Server   │
│ • File I/O      │
│ • Templates     │
└─────────────────┘
```

**🔧 Separation of Concerns**

- **Specification Layer**: Parse and validate user input (mesh specs, functions)
- **Configuration Layer**: Transform specs into explicit, normalized config
- **Generation Layer**: Create output artifacts (HTML, JS, schemas) from config
- **Runtime Layer**: Serve applications and handle deployment

**🎯 Single Source of Truth (SSOT)**

- The `generate_config()` method produces the canonical representation
- All downstream components (HTML generator, RJSF schemas, JS functions) consume only this config
- No scattered state or multiple sources of truth

**🔌 Dependency Injection & Plugin Architecture**

- Pluggable components for different output formats
- Registry pattern for optional tool detection (Jinja2, esbuild, etc.)
- Interface-based design allowing custom generators and processors

### Development Philosophy

**📚 Zero Dependencies by Design**

- Core functionality works with Python stdlib only
- Optional enhancements auto-detected and registered
- Reduces deployment complexity and increases reliability

**🧪 Test-Driven Development**

- Tests written first to clarify requirements and edge cases
- Comprehensive test coverage (24+ tests) ensuring behavioral correctness
- Integration tests verify end-to-end functionality

**📖 Documentation as Code**

- README examples are tested as part of the test suite
- Docstrings include type hints and behavioral descriptions
- Self-documenting code through clear naming and structure

**🌱 Incremental Complexity**

- Simple use cases work with minimal code
- Advanced features available through progressive disclosure
- Each abstraction level serves a clear purpose

### Contributor Guidelines

**🤝 What We Welcome**

- **New Generators**: Support for other UI frameworks (Vue, Angular, Svelte)
- **Input Parsers**: YAML/TOML mesh specs, Excel formula parsing, natural language
- **Enhanced Conventions**: More naming patterns, automatic grouping, layout hints
- **Performance Optimizations**: Faster propagation algorithms, caching strategies
- **Developer Experience**: Better error messages, debugging tools, IDE integration

**🎨 Code Style Expectations**

- **Functional first**: Prefer pure functions and data transformations
- **Type hints**: All public APIs should be fully annotated
- **Docstrings**: Include behavior descriptions and simple doctests where applicable
- **Modular design**: Single responsibility principle, composable components
- **Immutable data**: Avoid mutation, prefer transformation and copying

**🏗️ Architectural Consistency**

- New features should extend existing patterns rather than introduce new paradigms
- Maintain the declarative user interface - complexity hidden behind simple APIs
- Follow the SSOT principle - all generators work from the same configuration
- Preserve zero-dependency core with optional enhancements

**🔍 Testing Philosophy**

- Write tests first to clarify the expected behavior
- Test both happy paths and edge cases
- Include integration tests for user-facing workflows
- Ensure examples in documentation actually work

This framework embodies the principle that **complexity should be in the implementation, not the interface**. Users describe simple relationships; the framework handles the complexity of turning those into rich, interactive applications.

## License

MIT License - see LICENSE file for details.

## Running a tradeoff model headless

`rh.run(spec, n=5000, seed=0)` runs a `tradeoff-model/0.1` spec (a dict or a YAML/JSON path) with no UI: relations are evaluated by a whitelisted `ast` walker (no `eval`), `assumption` and `unknown` variables are drawn from one seeded Latin-hypercube sample (shared across scenarios), and the result gives percentiles, threshold shares and first-order variance shares. From a shell: `rh run model.yaml --n 5000 --seed 1 --format md`. Needs the `tradeoff` extra (numpy, scipy, PyYAML). With the `units` extra (Pint) installed, the `unit`s of `expr` relations are checked at load: a sum of metres and seconds, or cm read as mm in an expression with no number to convert it, gives a `UnitWarning` (see `rh.units` for what is and is not checked). Optional extensions: `x-scenarios` (per-scenario overrides of a value or `dist`) and `x-report` (`outputs`, `thresholds`, `sensitivity_of`).

With `objectives: [{maximize: id}, {minimize: id}]` in the spec, the report also marks which scenarios are on the Pareto front (`result.objectives()`). To ask the question backwards, lock every input but one and solve for it over its declared `range`: `rh.tradeoff_queries.solve(spec, "blur", 1.0, for_var="exposure")` returns every value of `exposure` at which the median blur is 1.

To decide what to find out first, `rh.tradeoff_queries.value_of_information(spec)` treats the scenarios as the choices and returns the expected value of perfect information, of knowing each unknown (EVPPI), and of each pilot that has a `simulate` function (EVSI, and ENBS once you price its cost with `rates=`). `groups={name: [unknowns]}` adds the worth of learning several unknowns together, and a pilot’s `simulate` may return several summaries per case (shape `(n, k)`).


# api.html.md

# API reference

| [`rh`](_autosummary/rh.html.md#module-rh)   | RH (Reactive Html Framework) - Transform variable relationships into interactive web apps.   |
|-----------------------------------------------------------------|----------------------------------------------------------------------------------------------|


# _autosummary/rh.html.md

# rh

RH (Reactive Html Framework) - Transform variable relationships into interactive web apps.

This package provides tools for creating reactive computational meshes where
variables can have bidirectional dependencies, automatically generating
interactive web interfaces with real-time updates.

### Functions

| [`run`](_autosummary/rh.html.md#rh.run)(\*args, \*\*kwargs)   | Run a tradeoff-model/0.1 spec headless; see `rh.tradeoff.run`.   |
|----------------------------------------------------------------------------|------------------------------------------------------------------|

### Classes

| [`MeshBuilder`](_autosummary/rh.html.md#rh.MeshBuilder)(mesh_spec, functions_spec[, ...])   | Main class for building reactive mesh applications.   |
|--------------------------------------------------------------------------------------------------|-------------------------------------------------------|

### *class* rh.MeshBuilder(mesh_spec, functions_spec, initial_values=dict(), field_overrides=dict(), ui_config=dict(), output_dir=None)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Main class for building reactive mesh applications.

A mesh defines relationships between variables through functions,
enabling bidirectional dependencies and real-time updates in web interfaces.

#### build_app(`*`, title='Mesh App', serve=False, port=8080, app_name=None, embed_rjsf=False, meta=None)

Generate complete HTML app with all assets bundled.

* **Parameters:**
  * **title** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Title for the HTML page
  * **serve** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool)) – Whether to start a development server
  * **port** ([`int`](https://docs.python.org/3/builtins/functions.html#int)) – Port for development server
  * **app_name** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – Name for the app (used for directory if output_dir not set)
* **Return type:**
  [`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path)
* **Returns:**
  Path to the generated HTML file

#### build_components_from_config(config)

Generate RJSF components from explicit config.

* **Parameters:**
  **config** ([`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Any`](https://docs.python.org/3/library/typing.html#typing.Any)]) – Configuration dictionary from generate_config()
* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Any`](https://docs.python.org/3/library/typing.html#typing.Any)]
* **Returns:**
  Dict with component specifications for external use

#### generate_config()

Generate explicit configuration from inputs and conventions.

This is the key method - everything downstream uses only this config.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Any`](https://docs.python.org/3/library/typing.html#typing.Any)]

#### serve(directory=None, port=8080)

Serve the app locally for development.

* **Parameters:**
  * **directory** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – Directory to serve (if not provided, the one of the last
    build_app, else output_dir, else the default app’s)
  * **port** ([`int`](https://docs.python.org/3/builtins/functions.html#int)) – Port to serve on

### rh.run(\*args, \*\*kwargs)

Run a tradeoff-model/0.1 spec headless; see `rh.tradeoff.run`.

### Modules

| [`conftest`](_autosummary/rh.conftest.html.md#module-rh.conftest)                 | Skip doctest collection of modules whose optional dependencies are absent.    |
|----------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------|
| [`core`](_autosummary/rh.core.html.md#module-rh.core)                         | Core RH (Reactive Html Framework) module.                                     |
| [`functions`](_autosummary/rh.functions.html.md#module-rh.functions)               | Functions module for JavaScript function resolution                           |
| [`generators`](_autosummary/rh.generators.html.md#module-rh.generators)             | Empty module init                                                             |
| [`spec`](_autosummary/rh.spec.html.md#module-rh.spec)                         | Spec module for parsing different mesh formats                                |
| [`templates`](_autosummary/rh.templates.html.md#module-rh.templates)               | Templates directory marker                                                    |
| [`tradeoff`](_autosummary/rh.tradeoff.html.md#module-rh.tradeoff)                 | Headless runner for a `tradeoff-model/0.1` spec.                              |
| [`tradeoff_queries`](_autosummary/rh.tradeoff_queries.html.md#module-rh.tradeoff_queries) | Queries over a `tradeoff-model/0.1` spec, beyond a plain run.                 |
| [`units`](_autosummary/rh.units.html.md#module-rh.units)                       | Unit warnings for a tradeoff spec's `expr` relations, when Pint is installed. |
| [`util`](_autosummary/rh.util.html.md#module-rh.util)                         | Utility functions for the RH framework.                                       |


# _autosummary/rh.conftest.html.md

# rh.conftest

Skip doctest collection of modules whose optional dependencies are absent.


# _autosummary/rh.core.html.md

# rh.core

Core RH (Reactive Html Framework) module.

This module implements the main MeshBuilder class for creating reactive
computational meshes with interactive web interfaces.

### Classes

| [`MeshBuilder`](_autosummary/rh.core.html.md#rh.core.MeshBuilder)(mesh_spec, functions_spec[, ...])   | Main class for building reactive mesh applications.   |
|--------------------------------------------------------------------------------------------------|-------------------------------------------------------|

### *class* rh.core.MeshBuilder(mesh_spec, functions_spec, initial_values=dict(), field_overrides=dict(), ui_config=dict(), output_dir=None)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Main class for building reactive mesh applications.

A mesh defines relationships between variables through functions,
enabling bidirectional dependencies and real-time updates in web interfaces.

#### build_app(`*`, title='Mesh App', serve=False, port=8080, app_name=None, embed_rjsf=False, meta=None)

Generate complete HTML app with all assets bundled.

* **Parameters:**
  * **title** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Title for the HTML page
  * **serve** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool)) – Whether to start a development server
  * **port** ([`int`](https://docs.python.org/3/builtins/functions.html#int)) – Port for development server
  * **app_name** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – Name for the app (used for directory if output_dir not set)
* **Return type:**
  [`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path)
* **Returns:**
  Path to the generated HTML file

#### build_components_from_config(config)

Generate RJSF components from explicit config.

* **Parameters:**
  **config** ([`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Any`](https://docs.python.org/3/library/typing.html#typing.Any)]) – Configuration dictionary from generate_config()
* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Any`](https://docs.python.org/3/library/typing.html#typing.Any)]
* **Returns:**
  Dict with component specifications for external use

#### generate_config()

Generate explicit configuration from inputs and conventions.

This is the key method - everything downstream uses only this config.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Any`](https://docs.python.org/3/library/typing.html#typing.Any)]

#### serve(directory=None, port=8080)

Serve the app locally for development.

* **Parameters:**
  * **directory** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – Directory to serve (if not provided, the one of the last
    build_app, else output_dir, else the default app’s)
  * **port** ([`int`](https://docs.python.org/3/builtins/functions.html#int)) – Port to serve on


# _autosummary/rh.functions.html.md

# rh.functions

Functions module for JavaScript function resolution


# _autosummary/rh.generators.html.md

# rh.generators

Empty module init

### Modules

| [`html`](_autosummary/rh.generators.html.html.md#module-rh.generators.html)   | HTML Generator for creating complete web applications from mesh configurations.   |
|-----------------------------------------------------------------------------------|-----------------------------------------------------------------------------------|


# _autosummary/rh.generators.html.html.md

# rh.generators.html

HTML Generator for creating complete web applications from mesh configurations.

### Classes

| [`HTMLGenerator`](_autosummary/rh.generators.html.html.md#rh.generators.html.HTMLGenerator)()   | Generates complete HTML applications from mesh configurations.   |
|--------------------------------------------------------------------|------------------------------------------------------------------|

### *class* rh.generators.html.HTMLGenerator

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Generates complete HTML applications from mesh configurations.

The generator builds a self-contained index.html that includes React, a
lightweight fallback form component, optional embedded vendor UMD for
RJSF (when embed_rjsf=True), and the mesh propagation runtime.

#### generate_app(config, title='Mesh App', embed_rjsf=False)

Return a full HTML document as a string for the provided mesh config.

- config: dict with keys schema, uiSchema, initial_values, mesh (dict of function deps), functions (optional)
- embed_rjsf: if True, embed the deterministic vendor UMD found in templates/vendor/rjsf-umd.js

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)


# _autosummary/rh.spec.html.md

# rh.spec

Spec module for parsing different mesh formats


# _autosummary/rh.templates.html.md

# rh.templates

Templates directory marker


# _autosummary/rh.tradeoff.html.md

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
`x-report` (`outputs`, `thresholds`, `sensitivity_of`). The spec’s
`objectives` are reported as a Pareto front over the scenarios. A scenario’s
`set` maps a non-derived variable to a number (a design value or a point
value) or to `{dist: ...}` (only for `assumption`/`unknown` variables);
anything else is an error. Scenarios share one uniform sample, so differences
between them are never sampling noise. Without
`x-scenarios`, `presets` (design values only) are used, else one `base`
scenario. Needs numpy, scipy and PyYAML (the `tradeoff` extra of rh).

### Functions

| [`evaluate`](_autosummary/rh.tradeoff.html.md#rh.tradeoff.evaluate)(expr, env)                             | Evaluate a whitelisted arithmetic expression over numpy arrays (no `eval`).   |
|--------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------|
| [`from_uniform`](_autosummary/rh.tradeoff.html.md#rh.tradeoff.from_uniform)(u, dist)                           | Map uniforms in (0, 1) through one `dist` given by percentiles.               |
| [`load_spec`](_autosummary/rh.tradeoff.html.md#rh.tradeoff.load_spec)(spec)                                 | Return a spec dict from a dict, or a `.yaml`/`.yml`/`.json` path.             |
| [`render_markdown`](_autosummary/rh.tradeoff.html.md#rh.tradeoff.render_markdown)(result)                         | Markdown report: percentiles, thresholds, constraints, objectives, variance.  |
| [`run`](_autosummary/rh.tradeoff.html.md#rh.tradeoff.run)(spec[, n, seed, scenarios, functions, ...]) | Run a `tradeoff-model/0.1` spec headless and return a `TradeoffResult`.       |

### Classes

| [`TradeoffResult`](_autosummary/rh.tradeoff.html.md#rh.tradeoff.TradeoffResult)(spec, samples, n, seed, uncertain)   | Samples (`{scenario: {variable: array}}`) plus the spec and run settings.   |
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
`constraints` are not applied here (see [`feasibility()`](_autosummary/rh.tradeoff.html.md#rh.tradeoff.TradeoffResult.feasibility)). Empty when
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
  [`TradeoffResult`](_autosummary/rh.tradeoff.html.md#rh.tradeoff.TradeoffResult)


# _autosummary/rh.tradeoff_queries.html.md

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

| [`solve`](_autosummary/rh.tradeoff_queries.html.md#rh.tradeoff_queries.solve)(spec, target, value, \*, for_var[, ...])     | Values of `for_var` at which the `percentile` of `target` equals `value`.   |
|-----------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------|
| [`value_of_information`](_autosummary/rh.tradeoff_queries.html.md#rh.tradeoff_queries.value_of_information)(spec, \*[, net_benefit, ...]) | What information is worth to the choice between the spec's scenarios.       |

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


# _autosummary/rh.units.html.md

# rh.units

Unit warnings for a tradeoff spec’s `expr` relations, when Pint is installed.

The runner computes with bare numbers, so a relation that mixes dimensions, or
scales such as cm and mm, gives a wrong answer without a word. [`check_units()`](_autosummary/rh.units.html.md#rh.units.check_units)
warns about that ([`UnitWarning`](_autosummary/rh.units.html.md#rh.units.UnitWarning)) before the run. It needs the `units`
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

| [`check_units`](_autosummary/rh.units.html.md#rh.units.check_units)(spec, order)   | Warn for each relation of `spec` whose units cannot be right.   |
|-----------------------------------------------------------------------------|-----------------------------------------------------------------|

### Exceptions

| [`UnitWarning`](_autosummary/rh.units.html.md#rh.units.UnitWarning)   | A relation whose declared units do not agree with each other.   |
|----------------------------------------------------------------|-----------------------------------------------------------------|

### *exception* rh.units.UnitWarning

Bases: [`UserWarning`](https://docs.python.org/3/builtins/exceptions.html#UserWarning)

A relation whose declared units do not agree with each other.

### rh.units.check_units(spec, order)

Warn for each relation of `spec` whose units cannot be right.

`order` lists the derived variables with each after those it reads.

* **Return type:**
  [`None`](https://docs.python.org/3/builtins/constants.html#None)


# _autosummary/rh.util.html.md

# rh.util

Utility functions for the RH framework.

### Functions

| [`get_app_directory`](_autosummary/rh.util.html.md#rh.util.get_app_directory)(app_name)              | Get a directory path for a named app within RH_APP_FOLDER.   |
|-------------------------------------------------------------------------------------------|--------------------------------------------------------------|
| [`serve_directory`](_autosummary/rh.util.html.md#rh.util.serve_directory)(directory[, port, host]) | Serve a directory using Python's built-in HTTP server.       |

### Classes

| [`PluginRegistry`](_autosummary/rh.util.html.md#rh.util.PluginRegistry)()   | Registry for managing optional tool plugins.   |
|---------------------------------------------------------------------|------------------------------------------------|

### *class* rh.util.PluginRegistry

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Registry for managing optional tool plugins.

#### get_handler(tool_type)

Return highest-priority available handler.

* **Parameters:**
  **tool_type** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Type of tool to get handler for
* **Returns:**
  Handler class or None if no handler available

#### register(tool_type, handler_class, priority=0)

Manual registration for custom handlers.

* **Parameters:**
  * **tool_type** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Type of tool (e.g., ‘template’, ‘bundler’)
  * **handler_class** – Handler class to register
  * **priority** ([`int`](https://docs.python.org/3/builtins/functions.html#int)) – Priority (higher number = higher priority)

### rh.util.get_app_directory(app_name)

Get a directory path for a named app within RH_APP_FOLDER.

* **Parameters:**
  **app_name** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Name of the app
* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)
* **Returns:**
  Full path to the app directory

### rh.util.serve_directory(directory, port=8080, host='localhost')

Serve a directory using Python’s built-in HTTP server.

* **Parameters:**
  * **directory** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Directory to serve
  * **port** ([`int`](https://docs.python.org/3/builtins/functions.html#int)) – Port to serve on
  * **host** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Host to bind to


# about-this-build.html.md

# About this build

This documentation was built on **2026-12-23 12:39 UTC** from commit d17d9c7 on branch master, for **rh 0.0.22** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.0.22) is behind the latest release on PyPI (0.0.23): `pip install rh` gives newer code than these docs describe.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | d17d9c7fca3575f262f306870c86e53221b362f8 |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/i2mint/rh             |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | i2mint/rh                                                                     |
| Run          | 51333972106                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | d17d9c7fca3575f262f306870c86e53221b362f8 (in the history of the built commit) |

## Tools

|          |         |
|----------|---------|
| epythet  | 0.2.26  |
| Sphinx   | 9.1.1   |
| docutils | 0.22.4  |
| Python   | 3.12.16 |

## Configuration as resolved

|               |                           |
|---------------|---------------------------|
| theme         | auto (Sphinx theme furo)  |
| accent        | #893365                   |
| api_generator | autosummary               |
| ignore        | tests/, scrap/, examples/ |
| agent_outputs | true                      |
| aggregates    | md                        |
| ai_artifacts  | true                      |

## Package on PyPI

Latest release: 0.0.23, newer than the documented version (0.0.22).

## Reproduce

```bash
git clone https://github.com/i2mint/rh && cd rh
git checkout d17d9c7fca3575f262f306870c86e53221b362f8
pip install "epythet==0.2.26"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).


