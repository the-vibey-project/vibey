# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The contracts for evidence-bounded status claims (ADR-0040, sub-doctrine 10.f).

Mirrors `vibey/domain/status_claim.py` (ADR-0016). Interfaces declare; they never
consume. The domain types the seams are declared over are imported under
TYPE_CHECKING only.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from datetime import datetime, timedelta

    from vibey.domain.engine.job import StoredJobState
    from vibey.domain.engine.phase import StoredPhase
    from vibey.domain.engine.status_claim import EvidenceSource, EvidenceStatus, StatusClaim


@runtime_checkable
class StatusClaimInterface(Protocol):
    """A status that names its object, its evidence source, its scope and its cutoff."""

    @property
    def subject(self) -> str: ...

    @property
    def status(self) -> EvidenceStatus: ...

    @property
    def source(self) -> EvidenceSource: ...

    @property
    def locator(self) -> str: ...

    @property
    def scope(self) -> str: ...

    @property
    def cutoff(self) -> datetime: ...

    @property
    def detail(self) -> str: ...

    def render(self) -> str:
        """The claim as one line a person can read."""
        ...

    def to_payload(self) -> dict[str, str]:
        """The claim as text-only fields a surface can serialise."""
        ...


@runtime_checkable
class StatusPolicyInterface(Protocol):
    """How stored job and project state maps onto the evidence vocabulary."""

    def for_job_state(self, state: StoredJobState) -> EvidenceStatus | None:
        """The status a job state evidences, or None for a terminal outcome the
        vocabulary does not name."""
        ...

    def for_project(
        self, phase: StoredPhase, queue_depth: Mapping[StoredJobState, int]
    ) -> tuple[EvidenceStatus, str]:
        """The status a project's phase and queue evidence, with the detail that says why."""
        ...

    def narrowest(self, statuses: Sequence[EvidenceStatus]) -> EvidenceStatus:
        """The status the sources support together; a contradiction is unknown."""
        ...

    def as_of(self, claim: StatusClaim, now: datetime, max_age: timedelta) -> StatusClaim:
        """The claim, or an unknown one when it is older than `max_age` at `now`."""
        ...
