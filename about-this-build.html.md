# About this build

This documentation was built on **2026-12-22 21:05 UTC** from commit 377f0dc on branch master, for **rh 0.0.22** (from pyproject.toml).

#### NOTE
Nothing suggests a mismatch: the tree was clean at the commit above, and the documented version is the one on PyPI.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 377f0dc8cd5d9d676ccc00cd7d5ef9bbade999f8 |
| Branch              | master                                   |
| Tags at this commit | 0.0.22                                   |
| Working tree        | clean                                    |
| Remote              | https://github.com/i2mint/rh             |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | i2mint/rh                                                                     |
| Run          | 51169061583                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | 136e9e6442e5c538bee160c905d3e217c7adfdd3 (in the history of the built commit) |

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

Latest release: 0.0.22, the same as the documented version.

## Reproduce

```bash
git clone https://github.com/i2mint/rh && cd rh
git checkout 377f0dc8cd5d9d676ccc00cd7d5ef9bbade999f8
pip install "epythet==0.2.26"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
