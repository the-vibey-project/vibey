# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `OperatorProjection` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.human_gate_record import HumanGateRecord
    from vibey.application.engine.contracts.project_record import ProjectRecord
    from vibey.application.engine.models.answer_plan import AnswerPlan
    from vibey.application.engine.models.condition import Condition
    from vibey.application.engine.models.surface_component import SurfaceComponent


@runtime_checkable
class OperatorProjectionInterface(Protocol):
    @staticmethod
    def reason_for_kind(kind: str) -> str:
        """`budget_exhausted` -> `BudgetExhausted`."""
        ...

    @staticmethod
    def project_conditions(
        project: ProjectRecord, open_gates: Sequence[HumanGateRecord]
    ) -> tuple[Condition, ...]:
        """The three conditions that answer an operator's actual questions: is it finished, is it stuck on me, and is it otherwise progressing."""
        ...

    @staticmethod
    def project_status(
        project: ProjectRecord, open_gates: Sequence[HumanGateRecord]
    ) -> dict[str, object]: ...

    @staticmethod
    def plan_answers(
        spec_answers: Mapping[str, object], open_gates: Sequence[HumanGateRecord]
    ) -> AnswerPlan:
        """Match `spec.answers` keys against gates that are actually open."""
        ...

    @staticmethod
    def surface_conditions(components: Sequence[SurfaceComponent]) -> tuple[Condition, ...]:
        """A surface is Ready when every listed Deployment has a pod serving."""
        ...

    @staticmethod
    def surface_status(surface: str, components: Sequence[SurfaceComponent]) -> dict[str, object]:
        """The status patch for one VibeySurface CR."""
        ...
