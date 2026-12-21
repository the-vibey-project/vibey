# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The job-dispatch envelope, the job queue names and the wait-tier plan (ADR-0044 §2, §3, §7).

Four pure pieces the queue port needs: the message that points at a `job` row, the names of
every job exchange and queue, the rule that picks a delay tier, and the configurable prefix
(12.c) that keeps vibey's objects apart from another application's on a shared broker. Only
the job side lives here; the loop-service run topology is `vibey.domain.engine.services.run_protocol`.
No clock, no I/O, no async.
"""

from __future__ import annotations

import functools
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, ClassVar
from uuid import UUID

from vibey.domain.engine.services.interfaces.job_dispatch_interface import JobDispatchInterface

if TYPE_CHECKING:
    from vibey.domain.engine.services.job_dispatch_codec import JobDispatchCodec


@dataclass(frozen=True, slots=True)
class JobDispatch(JobDispatchInterface):
    JOB_DISPATCH_SCHEMA: ClassVar = "vibey.job.dispatch/1"

    _KEYS: ClassVar = frozenset(
        {"schema", "job_id", "project_id", "dispatch_seq", "kind", "not_before"}
    )

    job_id: UUID
    project_id: UUID
    dispatch_seq: int
    kind: str
    not_before: datetime

    def __post_init__(self) -> None:
        if self.dispatch_seq < 1:
            raise ValueError(
                f"JobDispatch.dispatch_seq must be at least 1, got {self.dispatch_seq}"
            )
        if not self.kind:
            raise ValueError("JobDispatch.kind must not be empty")
        if self.not_before.utcoffset() is None:
            raise ValueError("JobDispatch.not_before must be timezone-aware")

    @property
    def message_id(self) -> str:
        return f"{self.job_id}:{self.dispatch_seq}"

    @classmethod
    @functools.cache
    def job_dispatch_codec(cls) -> JobDispatchCodec:
        from vibey.domain.engine.services.job_dispatch_codec import JobDispatchCodec

        return JobDispatchCodec()

    """The stateless codec; one instance serves every caller."""
