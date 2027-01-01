# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `MeasurementPresenter` offers; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.measurement import Measurement


@runtime_checkable
class MeasurementPresenterInterface(Protocol):
    def header(
        self,
        *,
        kind: str | None,
        name: str | None,
        fleet: UUID,
        project: UUID | None,
        measurements: Sequence[Measurement],
        read_at: datetime,
        unreadable: int,
        partial: int,
        cut: bool,
        unread_beyond: int | None,
    ) -> list[str]: ...

    def lines(self, measurements: Sequence[Measurement]) -> list[str]: ...

    def document(self, header: Sequence[str], measurements: Sequence[Measurement]) -> str: ...
