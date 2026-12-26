# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SurfacePresenter` offers; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Sequence

    from vibey.infrastructure.engine.models.surface_dead_letter_record import (
        SurfaceDeadLetterRecord,
    )


@runtime_checkable
class SurfacePresenterInterface(Protocol):
    """Renders the surface lanes' records for a person, or for a program."""

    def dead_letter_line(self, record: SurfaceDeadLetterRecord) -> str:
        """One parked operation on one line."""
        ...

    def dead_letters_human(self, records: Sequence[SurfaceDeadLetterRecord]) -> list[str]:
        """The lines, then how many there are."""
        ...

    def dead_letters_json(self, records: Sequence[SurfaceDeadLetterRecord]) -> str:
        """One JSON document holding every column of every row."""
        ...
