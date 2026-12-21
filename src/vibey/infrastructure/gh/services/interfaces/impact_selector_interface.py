# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.file_change import FileChange
    from vibey.infrastructure.gh.services.selection import Selection


@runtime_checkable
class ImpactSelectorInterface(Protocol):
    """Turns a change set and a map into a `Selection`; every doubt is `full`."""

    def select(
        self, changes: Sequence[FileChange], impact: Any, *, base: str, always: bool = ...
    ) -> Selection:
        """The tests `changes` can affect, or the full suite with the reasons why."""
        ...

    def full(self, *reasons: str, base: str = ...) -> Selection:
        """The full-suite selection, with the reasons given."""
        ...
