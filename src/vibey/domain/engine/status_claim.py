# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The evidence-bounded status vocabulary (ADR-0040, sub-doctrine 10.f).

A claim about implementation, completion, failure or live operation is tied to the object
it is about, the evidence it rests on, and the scope and cutoff of that evidence. Where
evidence is missing, stale or contradictory, the state is `unknown`, not whatever it last was.

Pure: no I/O, no clock. `datetime` is used for arithmetic and comparison only; the caller
supplies `now`.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from enum import StrEnum
from types import MappingProxyType
from typing import ClassVar, Final

from vibey.domain.engine.interfaces.status_claim_interface import StatusPolicyInterface
from vibey.domain.engine.job import JobState, StoredJobState, UnrecognizedJobState
from vibey.domain.engine.phase import Phase, StoredPhase


class EvidenceStatus(StrEnum):
    UNKNOWN = "unknown"
    ACTIVE = "active"
    BLOCKED = "blocked"
    FAILED = "failed"
    VERIFIED = "verified"
    PUBLISHED = "published"


class EvidenceSource(StrEnum):
    TRACKED_CODE = "tracked-code"
    TEST_RESULT = "test-result"
    REMOTE_RESPONSE = "remote-response"
    EVENT_STREAM = "event-stream"
    STORE_SNAPSHOT = "store-snapshot"
    """Vibey's own state rows (project, job, engine health) read at the cutoff. Those rows
    are neither tracked code nor an event stream."""


@dataclass(frozen=True, slots=True)
class StatusClaim:
    """One status, with the object, source, scope and cutoff that bound it."""

    subject: str
    status: EvidenceStatus
    source: EvidenceSource
    locator: str
    scope: str
    cutoff: datetime
    detail: str = ""

    def __post_init__(self) -> None:
        for name, value in (
            ("subject", self.subject),
            ("locator", self.locator),
            ("scope", self.scope),
        ):
            if not value.strip():
                raise ValueError(f"{name} must not be empty")
        if self.cutoff.utcoffset() is None:
            raise ValueError("cutoff must be timezone-aware")

    def render(self) -> str:
        d = f" ({self.detail})" if self.detail else ""
        return (
            f"{self.subject}: {self.status.value}{d} — scope: {self.scope}; "  # noqa: RUF001
            f"source: {self.source.value} ({self.locator}); cutoff: {self.cutoff.isoformat()}"
        )

    def to_payload(self) -> dict[str, str]:
        return {
            "subject": self.subject,
            "status": self.status.value,
            "detail": self.detail,
            "source": self.source.value,
            "locator": self.locator,
            "scope": self.scope,
            "cutoff": self.cutoff.isoformat(),
        }


class StatusPolicy:
    """Maps stored job and project state onto the vocabulary. Stateless."""

    _JOB_STATES: ClassVar[Mapping[JobState, EvidenceStatus | None]] = MappingProxyType(
        {
            JobState.READY: EvidenceStatus.ACTIVE,
            JobState.LEASED: EvidenceStatus.ACTIVE,
            JobState.AWAITING_HUMAN: EvidenceStatus.BLOCKED,
            JobState.AWAITING_CAPACITY: EvidenceStatus.BLOCKED,
            JobState.FAILED: EvidenceStatus.FAILED,
            # Terminal outcomes the vocabulary does not name: shown under their own name.
            JobState.SUCCEEDED: None,
            JobState.CANCELLED: None,
        }
    )
    # Agreement is only possible among statuses that can all be true at once, narrowest first.
    _COMPATIBLE: ClassVar[tuple[EvidenceStatus, ...]] = (
        EvidenceStatus.ACTIVE,
        EvidenceStatus.VERIFIED,
        EvidenceStatus.PUBLISHED,
    )

    def for_job_state(self, state: StoredJobState) -> EvidenceStatus | None:
        if isinstance(state, UnrecognizedJobState):
            return EvidenceStatus.UNKNOWN
        return self._JOB_STATES[state]

    def for_project(
        self, phase: StoredPhase, queue_depth: Mapping[StoredJobState, int]
    ) -> tuple[EvidenceStatus, str]:
        if not isinstance(phase, Phase):
            return EvidenceStatus.UNKNOWN, f"phase {phase.value} is not one this vibey knows"
        if phase is Phase.ABANDONED:
            return EvidenceStatus.FAILED, "phase abandoned"
        if phase is Phase.DONE:
            # A marker is not delivery (10.f): nothing here read verification evidence.
            return (
                EvidenceStatus.UNKNOWN,
                "phase done is a marker; this surface reads no verification evidence",
            )
        unknown = sum(
            count
            for state, count in queue_depth.items()
            if count > 0 and self.for_job_state(state) is EvidenceStatus.UNKNOWN
        )
        if unknown > 0:
            return EvidenceStatus.UNKNOWN, f"{unknown} job(s) in a state this vibey does not know"
        ready = queue_depth.get(JobState.READY, 0)
        leased = queue_depth.get(JobState.LEASED, 0)
        if ready + leased > 0:
            return EvidenceStatus.ACTIVE, f"ready {ready}, leased {leased}"
        human = queue_depth.get(JobState.AWAITING_HUMAN, 0)
        capacity = queue_depth.get(JobState.AWAITING_CAPACITY, 0)
        if human + capacity > 0:
            return EvidenceStatus.BLOCKED, f"awaiting_human {human}, awaiting_capacity {capacity}"
        return (
            EvidenceStatus.UNKNOWN,
            f"no job is ready, leased or parked in phase {phase.value}",
        )

    def narrowest(self, statuses: Sequence[EvidenceStatus]) -> EvidenceStatus:
        if not statuses:
            return EvidenceStatus.UNKNOWN
        if len(set(statuses)) == 1:
            return statuses[0]
        if all(status in self._COMPATIBLE for status in statuses):
            return min(statuses, key=self._COMPATIBLE.index)
        return EvidenceStatus.UNKNOWN

    def as_of(self, claim: StatusClaim, now: datetime, max_age: timedelta) -> StatusClaim:
        if now.utcoffset() is None:
            raise ValueError("now must be timezone-aware")
        if max_age < timedelta(0):
            raise ValueError("max_age must not be negative")
        age = now - claim.cutoff
        if age > max_age:
            return replace(
                claim,
                status=EvidenceStatus.UNKNOWN,
                detail=f"stale: observed {age} before {now.isoformat()}",
            )
        return claim


STATUS_POLICY: Final[StatusPolicyInterface] = StatusPolicy()

__all__ = [
    "STATUS_POLICY",
    "EvidenceSource",
    "EvidenceStatus",
    "StatusClaim",
    "StatusPolicy",
]
