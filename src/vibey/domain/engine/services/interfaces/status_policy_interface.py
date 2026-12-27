# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.evidence_status import EvidenceStatus


@runtime_checkable
class StatusPolicyInterface(Protocol):
    """How stored job and project state maps onto the evidence vocabulary."""

    def for_job_state(self, state: Any) -> EvidenceStatus | None:
        """The status a job state evidences, or None for a terminal outcome the
        vocabulary does not name."""
        ...

    def for_project(self, phase: Any, queue_depth: Mapping[Any, int]) -> tuple[EvidenceStatus, str]:
        """The status a project's phase and queue evidence, with the detail that says why."""
        ...

    def narrowest(self, statuses: Sequence[EvidenceStatus]) -> EvidenceStatus:
        """The status the sources support together; a contradiction is unknown."""
        ...

    def as_of(self, claim: Any, now: datetime, max_age: timedelta) -> Any:
        """The claim, or an unknown one when it is older than `max_age` at `now`."""
        ...
