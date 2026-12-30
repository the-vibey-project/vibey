# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.file_reference import FileReference
    from vibey.domain.engine.models.unresolved_reference import UnresolvedReference
    from vibey.domain.engine.services.interfaces.referencing_item_interface import (
        ReferencingItemInterface,
    )


@runtime_checkable
class PlanReferenceCheckerInterface(Protocol):
    """Finds the files a plan's verification runs or reads that nothing provides."""

    def references(self, command: str) -> tuple[FileReference, ...]:
        """The checkout files one command executes or reads, in order, and the ones it
        creates -- each classified; an unparseable command names none."""
        ...

    def unresolved(
        self,
        items: Sequence[ReferencingItemInterface],
        *,
        exists: Callable[[str], bool],
        directory: str | Callable[[str], str] = "",
    ) -> tuple[UnresolvedReference, ...]:
        """Every executed or read file that is neither in the checkout (`exists`) nor
        created by the item itself, an item it depends on, or an earlier command."""
        ...

    def violations(
        self,
        items: Sequence[ReferencingItemInterface],
        *,
        exists: Callable[[str], bool],
        directory: str | Callable[[str], str] = "",
    ) -> tuple[str, ...]:
        """`unresolved`, one sentence per item naming every missing path; empty is sound."""
        ...

    def program_words(self, words: list[str]) -> list[str]:
        """The command itself: leading assignments and pass-through runners removed."""
        ...
