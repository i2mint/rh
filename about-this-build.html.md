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
