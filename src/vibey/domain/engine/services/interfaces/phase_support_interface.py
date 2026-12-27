# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PhaseSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.contracts.transition_request import TransitionRequest
    from vibey.domain.engine.models.finding_ref import FindingRef
    from vibey.domain.engine.models.phase import Phase
    from vibey.domain.engine.models.phase_state import PhaseState
    from vibey.domain.engine.models.visual_decision import VisualDecision


@runtime_checkable
class PhaseSupportInterface(Protocol):
    @staticmethod
    def evaluate_transition(state: PhaseState, request: TransitionRequest) -> Any: ...

    @staticmethod
    def next_phase_after_design(
        *, visual_decision: VisualDecision, spec_is_buildable: bool
    ) -> Phase:
        """Choose the optional visual interstitial or the direct BUILD path."""
        ...

    @staticmethod
    def next_phase_after_review(findings: Sequence[FindingRef], *, strict_loopback: bool) -> Phase:
        """The routing decision from ADR-0010, isolated so it is trivially testable."""
        ...

    @staticmethod
    def next_phase_after_deploy_review(
        findings: Sequence[FindingRef] = ...,
        *,
        demo_accepted: bool = ...,
        target_changed: bool = ...,
        retry_unambiguous: bool = ...,
        code_defect: bool = ...,
    ) -> Phase:
        """The routing decision from ADR-0013 for Phase ⑥ DEPLOY REVIEW."""
        ...
