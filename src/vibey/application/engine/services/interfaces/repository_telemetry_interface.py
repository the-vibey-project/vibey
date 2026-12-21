# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class RepositoryTelemetryInterface(Protocol):
    """What the queue, gate and ledger repositories report as they commit.

    Separate from `TelemetryMetrics`, which the orchestration paths use: a repository
    reports only a write that happened, never a decision, and a repository built without
    one (every test, every tool that opens the database) reports nothing.
    """

    def record_job_transition(self, project_id: UUID, transition: str) -> None: ...

    def record_leases_reaped(self, count: int) -> None: ...

    def record_queue_depth(self, project_id: UUID, depth_by_state: Mapping[str, int]) -> None: ...

    def record_gate(self, project_id: UUID, kind: str, outcome: str) -> None: ...

    def record_ledger_append(
        self, project_id: UUID, kind: str, duration_seconds: float
    ) -> None: ...
