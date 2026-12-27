# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""An `EternityRecorderInterface` that keeps what it was told."""

from __future__ import annotations

from uuid import UUID

from vibey.application.engine.services.interfaces.eternity_recorder_interface import (
    EternityRecorderInterface,
)
from vibey.domain.engine.models.eternity_hold import EternityHold


class InMemoryEternityRecorder(EternityRecorderInterface):
    def __init__(self) -> None:
        self.recorded: list[tuple[UUID, str, str]] = []

    async def backed_off(self, project_id: UUID, hold: EternityHold, *, owner: str) -> None:
        self.recorded.append((project_id, hold.detail, owner))
