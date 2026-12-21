# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Abandon` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.cli.engine.services.interfaces.abandon_command_interface import (
        AbandonCommandInterface,
    )
    from vibey.cli.engine.services.interfaces.abandon_presenter_interface import (
        AbandonPresenterInterface,
    )


@runtime_checkable
class AbandonInterface(Protocol):
    @classmethod
    def abandon_presenter(cls) -> AbandonPresenterInterface: ...

    @classmethod
    def abandon_instance(cls) -> AbandonCommandInterface: ...

    @staticmethod
    def abandon(
        project_id: UUID,
        reason: str,
        by: str | None = ...,
        as_json: bool = ...,
        dry_run: bool = ...,
    ) -> None:
        """Abandon a project that is not going to finish: its jobs are cancelled, its gates withdrawn, and the move is recorded on its ledger with the reason."""
        ...
