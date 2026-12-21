# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `RotationCursorRepositorySupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.rotation_cursor_row_mapper import (
        RotationCursorRowMapper,
    )


@runtime_checkable
class RotationCursorRepositorySupportInterface(Protocol):
    @classmethod
    def cursor_rows(cls) -> RotationCursorRowMapper: ...
