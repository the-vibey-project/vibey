# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import datetime, timedelta
from types import MappingProxyType
from typing import ClassVar

from vibey.domain.engine.models.evidence_status import EvidenceStatus
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.unrecognized_job_state import UnrecognizedJobState
from vibey.domain.engine.services.interfaces.status_policy_interface import StatusPolicyInterface
from vibey.domain.engine.services.job import StoredJobState
from vibey.domain.engine.services.phase_support import StoredPhase
from vibey.domain.engine.services.status_claim import StatusClaim


class StatusPolicy(StatusPolicyInterface):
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
