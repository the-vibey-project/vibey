# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.human_gate_record import HumanGateRecord


@runtime_checkable
class OpenGateReaderInterface(Protocol):
    """The gates a project is parked on."""

    async def open_for_project(self, project_id: UUID) -> tuple[HumanGateRecord, ...]:
        """Gates raised for this project and not yet answered, oldest first."""
        ...
