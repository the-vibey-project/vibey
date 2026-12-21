# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.rotation_cursor_repository_interface import (
    RotationCursorRepositoryInterface,
)


@runtime_checkable
class PostgresRotationCursorRepositoryInterface(RotationCursorRepositoryInterface, Protocol):
    """The Postgres implementation of the rotation cursor port."""
