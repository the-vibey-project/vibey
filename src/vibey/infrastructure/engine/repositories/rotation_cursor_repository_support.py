# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools

from vibey.infrastructure.engine.models.rotation_cursor_row_mapper import RotationCursorRowMapper
from vibey.infrastructure.engine.repositories.interfaces.rotation_cursor_repository_support_interface import (
    RotationCursorRepositorySupportInterface,
)


class RotationCursorRepositorySupport(RotationCursorRepositorySupportInterface):
    """Postgres repository for rotation_cursor table.

    The rotation_cursor table persists the SWRR (smooth weighted round robin) state
    per project per engine. This state is updated transactionally with job leasing
    to ensure crash-safety.
    """

    @classmethod
    @functools.cache
    def cursor_rows(cls) -> RotationCursorRowMapper:
        return RotationCursorRowMapper()

    """The one row mapper every read of `rotation_cursor` shares. Stateless."""
