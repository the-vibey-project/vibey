# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `EffortSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.effort import Effort
    from vibey.domain.engine.models.finding_ref import FindingRef


@runtime_checkable
class EffortSupportInterface(Protocol):
    @staticmethod
    def effort_for_attempt(base: Effort, attempt: int) -> Effort:
        """Phase 2 escalation. Never lowers below base; saturates at HIGH."""
        ...

    @staticmethod
    def forces_rotation(previous: Effort, current: Effort) -> bool: ...

    @staticmethod
    def triage_required_effort(findings: Sequence[FindingRef]) -> Effort:
        """Calculates required execution effort for a set of triaged findings."""
        ...
