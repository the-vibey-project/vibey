# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DesignSpecSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.models.design_event import DesignEvent
    from vibey.domain.engine.models.ledger_event import LedgerEvent
    from vibey.domain.engine.models.transition_evidence import TransitionEvidence
    from vibey.domain.engine.models.visual_decision import VisualDecision
    from vibey.domain.engine.services.interfaces.design_spec_interface import DesignSpecInterface


@runtime_checkable
class DesignSpecSupportInterface(Protocol):
    @staticmethod
    def build_design_evidence(
        spec: DesignSpecInterface,
        *,
        open_blocking_questions: int,
        accepted: bool,
        visual_decision: VisualDecision = ...,
        unsettled_design_jobs: int = ...,
    ) -> TransitionEvidence: ...

    @staticmethod
    def count_open_blocking_questions(events: Sequence[DesignEvent | LedgerEvent]) -> int: ...

    @staticmethod
    def render_design_artifacts(
        spec: DesignSpecInterface,
        *,
        decisions: Sequence[str] = ...,
        assumptions: Sequence[str] = ...,
    ) -> dict[str, str]: ...
