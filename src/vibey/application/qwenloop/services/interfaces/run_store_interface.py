# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from vibey.domain.qwenloop.models.follow_up import FollowUp


class RunStoreInterface(Protocol):
    def create(self, run_id: str, metadata: dict[str, object]) -> Path: ...

    def append_event(self, run_id: str, event: dict[str, object]) -> None: ...

    def write_snapshot(self, run_id: str, snapshot: dict[str, object]) -> None: ...

    def read_control(self, run_id: str) -> list[dict[str, object]]: ...

    def take_prompts(self, run_id: str) -> Sequence[FollowUp]:
        """Pending follow-ups, oldest first; each is taken once and never offered again."""
        ...
