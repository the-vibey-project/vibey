# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for emitting a quoted passage. Interfaces declare; they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.quoted_passage import QuotedPassage


@runtime_checkable
class QuotedPassageRendererInterface(Protocol):
    def markdown(self, passage: QuotedPassage) -> str:
        """The quotation with its attribution and licence, as one block."""
        ...

    def record(self, passage: QuotedPassage) -> dict[str, str]:
        """The same, for a JSON manifest."""
        ...
