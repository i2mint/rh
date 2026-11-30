"""
RH (Reactive Html Framework) - Transform variable relationships into interactive web apps.

This package provides tools for creating reactive computational meshes where
variables can have bidirectional dependencies, automatically generating
interactive web interfaces with real-time updates.
"""

from .core import MeshBuilder


def run(*args, **kwargs):
    """Run a tradeoff-model/0.1 spec headless; see ``rh.tradeoff.run``."""
    from .tradeoff import run as _run

    return _run(*args, **kwargs)


__all__ = ["MeshBuilder", "run"]
