# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for judging and ordering a BUILD decomposition as a whole."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class PlannedItemInterface(Protocol):
    """What the planner reads of a work item: who it is, what it satisfies,
    and what it waits for."""

    @property
    def item_id(self) -> str: ...

    @property
    def acceptance_ids(self) -> tuple[str, ...]: ...

    @property
    def depends_on(self) -> tuple[str, ...]: ...
