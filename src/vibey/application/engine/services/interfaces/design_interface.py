# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Design` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.models.design_event import DesignEvent
    from vibey.application.engine.models.design_question import DesignQuestion
    from vibey.application.engine.models.design_stage import DesignStage
    from vibey.application.engine.models.research_result import ResearchResult
    from vibey.application.engine.services.interfaces.question_batch_interface import (
        QuestionBatchInterface,
    )
    from vibey.domain.engine.models.engine_id import EngineId
    from vibey.domain.engine.models.job_requirement import JobRequirement


@runtime_checkable
class DesignInterface(Protocol):
    @staticmethod
    def stages_for_cycle(cycle: int) -> tuple[DesignStage, ...]:
        """Cycle 1 runs the full 7-stage elicitation. Cycle > 1 is a re-entrant design scoped to specific findings driving loop-back (<= 5 question batches)."""
        ...

    @staticmethod
    def build_question_batch(
        stage: DesignStage, questions: tuple[DesignQuestion, ...]
    ) -> QuestionBatchInterface: ...

    @staticmethod
    def answer_questions(
        questions: Sequence[DesignQuestion], answers: Mapping[str, str], *, now: datetime
    ) -> tuple[DesignEvent, ...]: ...

    @staticmethod
    def finalize_questions(
        questions: Sequence[DesignQuestion], *, answered_ids: frozenset[str], now: datetime
    ) -> tuple[DesignEvent, ...]: ...

    @staticmethod
    def research_event(result: ResearchResult, *, now: datetime) -> DesignEvent: ...

    @staticmethod
    def synthesizer_requirement(interviewers: Sequence[EngineId]) -> JobRequirement: ...
