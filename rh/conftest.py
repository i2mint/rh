"""Skip doctest collection of modules whose optional dependencies are absent."""

import importlib.util

collect_ignore = []
if any(importlib.util.find_spec(m) is None for m in ("numpy", "scipy", "yaml")):
    collect_ignore += ["tradeoff.py", "tradeoff_queries.py"]
