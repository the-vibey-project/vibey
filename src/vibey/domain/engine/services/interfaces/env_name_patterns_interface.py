# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol, runtime_checkable


@runtime_checkable
class EnvNamePatternsInterface(Protocol):
    """Which environment variable names a run's environment is made of."""

    patterns: tuple[str, ...]

    def matches(self, name: str) -> bool: ...

    def select(self, environ: Mapping[str, str]) -> tuple[tuple[str, str], ...]: ...
