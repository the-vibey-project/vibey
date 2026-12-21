# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Iterator
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.runners.models.credential_redaction_interface import (
        CredentialRedactionInterface,
    )


@runtime_checkable
class CredentialShapeInterface(Protocol):
    """One vendor's credential: a short prefix, then character-class runs."""

    prefix: str

    def matches(
        self, text: str, cursor_factory: CredentialRedactionInterface.RunCursorFactory
    ) -> Iterator[tuple[int, int]]:
        """Every `(start, stop)` match in `text` in start order, one per start, including one
        that starts inside another; each costs one cursor lookup per segment."""
        ...
