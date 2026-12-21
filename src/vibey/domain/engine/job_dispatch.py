# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The job-dispatch envelope, the job queue names and the wait-tier plan (ADR-0044 §2, §3, §7).

Four pure pieces the queue port needs: the message that points at a `job` row, the names of
every job exchange and queue, the rule that picks a delay tier, and the configurable prefix
(12.c) that keeps vibey's objects apart from another application's on a shared broker. Only
the job side lives here; the loop-service run topology is `vibey.domain.engine.run_protocol`.
No clock, no I/O, no async.
"""

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Final
from uuid import UUID

from vibey.domain.engine.errors import MalformedDispatch
from vibey.domain.engine.interfaces.job_dispatch_interface import JobDispatchCodecInterface

JOB_DISPATCH_SCHEMA: Final = "vibey.job.dispatch/1"

_KEYS: Final = frozenset({"schema", "job_id", "project_id", "dispatch_seq", "kind", "not_before"})


@dataclass(frozen=True, slots=True)
class JobDispatch:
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


class JobDispatchCodec:
    def encode(self, dispatch: JobDispatch) -> dict[str, object]:
        return {
            "schema": JOB_DISPATCH_SCHEMA,
            "job_id": str(dispatch.job_id),
            "project_id": str(dispatch.project_id),
            "dispatch_seq": dispatch.dispatch_seq,
            "kind": dispatch.kind,
            "not_before": dispatch.not_before.isoformat(),
        }

    def decode(self, raw: Mapping[str, object]) -> JobDispatch:
        if not isinstance(raw, Mapping):
            raise MalformedDispatch(f"a dispatch must be an object, got {type(raw).__name__}")
        if raw.get("schema") != JOB_DISPATCH_SCHEMA:
            raise MalformedDispatch(
                f"a dispatch needs schema {JOB_DISPATCH_SCHEMA!r}, got {raw.get('schema')!r}"
            )
        if set(raw) != _KEYS:
            missing = sorted(_KEYS - set(raw))
            extra = sorted(set(raw) - _KEYS)
            raise MalformedDispatch(
                f"a dispatch has exactly {sorted(_KEYS)}: missing {missing}, extra {extra}"
            )
        seq, kind = raw["dispatch_seq"], raw["kind"]
        if type(seq) is not int:
            raise MalformedDispatch(f"dispatch_seq must be an integer, got {seq!r}")
        if not isinstance(kind, str):
            raise MalformedDispatch(f"kind must be a string, got {kind!r}")
        try:
            return JobDispatch(
                job_id=UUID(self._text(raw, "job_id")),
                project_id=UUID(self._text(raw, "project_id")),
                dispatch_seq=seq,
                kind=kind,
                not_before=datetime.fromisoformat(self._text(raw, "not_before")),
            )
        except ValueError as exc:
            raise MalformedDispatch(str(exc)) from exc

    def to_bytes(self, dispatch: JobDispatch) -> bytes:
        return json.dumps(self.encode(dispatch), sort_keys=True).encode("utf-8")

    def from_bytes(self, data: bytes) -> JobDispatch:
        try:
            raw = json.loads(data.decode("utf-8"))
        except ValueError as exc:
            raise MalformedDispatch(f"a dispatch body is not JSON: {exc}") from exc
        return self.decode(raw)

    @staticmethod
    def _text(raw: Mapping[str, object], key: str) -> str:
        value = raw[key]
        if not isinstance(value, str):
            raise MalformedDispatch(f"{key} must be a string, got {value!r}")
        return value


JOB_DISPATCH_CODEC: Final[JobDispatchCodecInterface] = JobDispatchCodec()
"""The stateless codec; one instance serves every caller."""


class QueueNames:
    """The job exchanges, queues and routing keys under one configurable `[bus] prefix`."""

    def __init__(self, prefix: str = "vibey") -> None:
        self._prefix = prefix

    def jobs_exchange(self) -> str:
        return f"{self._prefix}.jobs"

    def project_queue(self, project_id: UUID) -> str:
        return f"{self._prefix}.jobs.{project_id}"

    def project_key(self, project_id: UUID) -> str:
        return f"job.{project_id}"

    def project_bindings(self, project_id: UUID) -> tuple[str, str]:
        return (f"job.{project_id}", f"*.job.{project_id}")

    def wait_exchange(self) -> str:
        return f"{self._prefix}.jobs.wait"

    def wait_queue(self, tier_seconds: int) -> str:
        return f"{self._prefix}.jobs.wait.w{self._label(tier_seconds)}"

    def wait_key(self, tier_seconds: int, project_id: UUID) -> str:
        return f"w{self._label(tier_seconds)}.job.{project_id}"

    def wait_binding(self, tier_seconds: int) -> str:
        return f"w{self._label(tier_seconds)}.#"

    def dead_exchange(self) -> str:
        return f"{self._prefix}.jobs.dlx"

    def dead_queue(self) -> str:
        return f"{self._prefix}.jobs.dead"

    @staticmethod
    def _label(seconds: int) -> str:
        if seconds < 60:
            return f"{seconds}s"
        if seconds < 3600 and seconds % 60 == 0:
            return f"{seconds // 60}m"
        if seconds % 3600 == 0:
            return f"{seconds // 3600}h"
        return f"{seconds}s"


class WaitTierPlan:
    def __init__(self, tiers_seconds: Sequence[int]) -> None:
        tiers = tuple(tiers_seconds)
        if not tiers:
            raise ValueError("a wait-tier plan needs at least one tier")
        if any(t < 1 for t in tiers):
            raise ValueError(f"every wait tier must be at least 1 second, got {tiers}")
        if any(later <= earlier for earlier, later in zip(tiers, tiers[1:], strict=False)):
            raise ValueError(f"wait tiers must be strictly ascending, got {tiers}")
        self._tiers = tiers

    @property
    def tiers_seconds(self) -> tuple[int, ...]:
        return self._tiers

    def choose(self, remaining: timedelta) -> int | None:
        seconds = remaining.total_seconds()
        if seconds <= 0:
            return None
        fitting = [tier for tier in self._tiers if tier <= seconds]
        return fitting[-1] if fitting else self._tiers[0]
