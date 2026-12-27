# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    pass


@runtime_checkable
class ImpactPlannerInterface(Protocol):
    """Loads everything a decision needs and never raises: a failure is a full selection."""

    def plan(self, *, base: str, only: Sequence[str] | None = ..., always: bool = ...) -> Any:
        """The selection for the diff against `base` (or for the files `only` names)."""
        ...
