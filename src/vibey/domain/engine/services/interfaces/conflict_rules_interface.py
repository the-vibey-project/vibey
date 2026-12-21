# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    pass


@runtime_checkable
class ConflictRulesInterface(Protocol):
    """Reads `table=rule` overrides onto the synced tables."""

    def apply(self, text: str, specs: Sequence[Any] = ...) -> tuple[Any, ...]: ...
