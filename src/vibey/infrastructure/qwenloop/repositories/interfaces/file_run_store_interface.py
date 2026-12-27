# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `FileRunStore` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.qwenloop.models.follow_up import FollowUp


@runtime_checkable
class FileRunStoreInterface(Protocol):
    def create(self, run_id: str, metadata: dict[str, object]) -> Path: ...

    def append_event(self, run_id: str, event: dict[str, object]) -> None: ...

    def write_snapshot(self, run_id: str, snapshot: dict[str, object]) -> None: ...

    def read_control(self, run_id: str) -> list[dict[str, object]]: ...

    def take_prompts(self, run_id: str) -> list[FollowUp]:
        """Pending `prompt` controls, oldest first (their names begin with the time they were sent). Each is moved to `control/ack` as it is taken, so a follow-up reaches the model once, even if the process starts again. Anything else in the inbox is left alone."""
        ...
