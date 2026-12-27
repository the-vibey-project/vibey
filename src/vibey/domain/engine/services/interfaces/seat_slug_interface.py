# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Interfaces for the residency domain.

Copied structure from other interface modules.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Protocol, runtime_checkable


@runtime_checkable
class SeatSlugInterface(Protocol):
    def of(self, name: str) -> str: ...

    def of_paid(self, engine_id: str, model: str | None = ...) -> str: ...

    def unique(self, names: Sequence[str]) -> Mapping[str, str]: ...
