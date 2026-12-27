# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SlicePlan` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.slice_layer import SliceLayer


@runtime_checkable
class SlicePlanInterface(Protocol):
    def layers_used(self) -> tuple[SliceLayer, ...]: ...

    def path_of(self, item_id: str) -> tuple[str, ...]:
        """The slice ids from the outermost group down to the item's story; empty if none."""
        ...

    def titles_of(self, item_id: str) -> tuple[str, ...]:
        """The titles along `path_of`, so a job can say which feature set it serves."""
        ...

    def violations(self, item_ids: Sequence[str]) -> tuple[str, ...]:
        """Every way the slicing is unsound for `item_ids`; empty means it can be used."""
        ...
