# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping, Sequence

from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.escalation_exhausted import EscalationExhausted
from vibey.domain.engine.models.finding_ref import FindingRef
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.severity import Severity
from vibey.domain.engine.services.interfaces.effort_support_interface import EffortSupportInterface


class EffortSupport(EffortSupportInterface):
    """The module-level members that lived in `vibey.domain.engine.services.effort_support`."""

    PHASE_BASE_EFFORT: Mapping[Phase, Effort] = {
        Phase.DESIGN: Effort.HIGH,
        Phase.VISUAL_DESIGN: Effort.HIGH,
        Phase.BUILD: Effort.LOW,
        Phase.REVIEW: Effort.HIGH,
        Phase.DEPLOY_DESIGN: Effort.HIGH,
        Phase.DEPLOY_EXECUTE: Effort.LOW,
        Phase.DEPLOY_REVIEW: Effort.HIGH,
        Phase.DEPLOY: Effort.LOW,
    }

    BUILD_LADDER: tuple[Effort, ...] = (
        Effort.LOW,
        Effort.LOW,
        Effort.STANDARD,
        Effort.STANDARD,
        Effort.HIGH,
        Effort.HIGH,
    )

    BUILD_LADDER_EXHAUSTED = len(BUILD_LADDER)  # attempt 7 -> human gate

    @staticmethod
    def effort_for_attempt(base: Effort, attempt: int) -> Effort:
        """Phase 2 escalation. Never lowers below base; saturates at HIGH."""
        if attempt <= 0:
            raise ValueError("attempt is 1-based")
        if attempt > EffortSupport.BUILD_LADDER_EXHAUSTED:
            raise EscalationExhausted(attempt)
        return max(base, EffortSupport.BUILD_LADDER[attempt - 1])

    @staticmethod
    def forces_rotation(previous: Effort, current: Effort) -> bool:
        return current > previous

    @staticmethod
    def triage_required_effort(findings: Sequence[FindingRef]) -> Effort:
        """Calculates required execution effort for a set of triaged findings.

        Critical findings unconditionally demand MAX effort.
        """
        if any(f.severity is Severity.CRITICAL for f in findings):
            return Effort.MAX
        if any(f.severity is Severity.HIGH for f in findings):
            return Effort.HIGH
        if any(f.severity is Severity.MEDIUM for f in findings):
            return Effort.STANDARD
        return Effort.LOW
