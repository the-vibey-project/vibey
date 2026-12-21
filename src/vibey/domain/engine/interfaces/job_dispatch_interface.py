# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The contracts for the job-dispatch envelope, the job queue names and the wait-tier plan.

Mirrors `vibey/domain/job_dispatch.py` (ADR-0016). Interfaces declare; they never consume.
The domain types the seams are declared over are imported under TYPE_CHECKING only.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Mapping
    from datetime import timedelta
    from uuid import UUID

    from vibey.domain.engine.job_dispatch import JobDispatch


@runtime_checkable
class JobDispatchCodecInterface(Protocol):
    def encode(self, dispatch: JobDispatch) -> dict[str, object]:
        """The dispatch as a JSON object with exactly the schema's keys."""
        ...

    def decode(self, raw: Mapping[str, object]) -> JobDispatch:
        """The dispatch an object describes; raises MalformedDispatch for anything else."""
        ...

    def to_bytes(self, dispatch: JobDispatch) -> bytes:
        """The dispatch as UTF-8 JSON with sorted keys."""
        ...

    def from_bytes(self, data: bytes) -> JobDispatch:
        """The dispatch a message body describes; raises MalformedDispatch for anything else."""
        ...


@runtime_checkable
class QueueNamesInterface(Protocol):
    def jobs_exchange(self) -> str: ...

    def project_queue(self, project_id: UUID) -> str: ...

    def project_key(self, project_id: UUID) -> str: ...

    def project_bindings(self, project_id: UUID) -> tuple[str, str]: ...

    def wait_exchange(self) -> str: ...

    def wait_queue(self, tier_seconds: int) -> str: ...

    def wait_key(self, tier_seconds: int, project_id: UUID) -> str: ...

    def wait_binding(self, tier_seconds: int) -> str: ...

    def dead_exchange(self) -> str: ...

    def dead_queue(self) -> str: ...


@runtime_checkable
class WaitTierPlanInterface(Protocol):
    @property
    def tiers_seconds(self) -> tuple[int, ...]: ...

    def choose(self, remaining: timedelta) -> int | None:
        """The delay tier for a wait of `remaining`, or None when nothing is left to wait."""
        ...
