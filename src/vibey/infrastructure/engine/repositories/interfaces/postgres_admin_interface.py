# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PostgresAdmin` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.postgres_command_result import PostgresCommandResult
    from vibey.infrastructure.engine.services.interfaces.postgres_local_service_interface import (
        PostgresLocalServiceInterface,
    )


@runtime_checkable
class PostgresAdminInterface(Protocol):
    @classmethod
    def for_local(
        cls,
        service: PostgresLocalServiceInterface,
        *,
        admin_user: str | None,
        current_user: str,
        which: Callable[[str], str | None] = ...,
        effective_uid: Callable[[], int] = ...,
    ) -> PostgresAdminInterface: ...

    def query(self, sql: str, database: str) -> tuple[str, ...]: ...

    def execute(self, sql: str, database: str) -> None: ...

    @staticmethod
    def run(argv: tuple[str, ...], stdin: str) -> PostgresCommandResult:
        """Run `argv` with `stdin` as its input, from `/` (an account sudo switches to may not read the person's folder). A process that could not run is exit 1, never a raise."""
        ...
