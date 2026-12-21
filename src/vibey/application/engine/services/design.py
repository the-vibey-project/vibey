# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from datetime import datetime

from vibey.application.engine.models.design_event import DesignEvent
from vibey.application.engine.models.design_question import DesignQuestion
from vibey.application.engine.models.design_stage import DesignStage
from vibey.application.engine.models.research_result import ResearchResult
from vibey.application.engine.services.interfaces.design_interface import DesignInterface
from vibey.application.engine.services.question_batch import QuestionBatch
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.job_requirement import JobRequirement
from vibey.domain.engine.models.provenance import Provenance


class Design(DesignInterface):
    """Phase 1 DESIGN protocol primitives.

    The application owns interactive turn-taking. Engines may propose the question
    wording, but this module enforces the seven-stage order, bounded batches,
    defaults, ledger lifecycle, untrusted research provenance, and the independent
    synthesizer constraint.
    """

    DESIGN_STAGES = tuple(DesignStage)

    REENTRANT_DESIGN_STAGES: tuple[DesignStage, ...] = (
        DesignStage.EXAMPLE_MAPPING,
        DesignStage.WALKING_SKELETON,
        DesignStage.NFR_PLANGUAGE,
        DesignStage.PREMORTEM,
    )

    @staticmethod
    def stages_for_cycle(cycle: int) -> tuple[DesignStage, ...]:
        """Cycle 1 runs the full 7-stage elicitation. Cycle > 1 is a re-entrant
        design scoped to specific findings driving loop-back (<= 5 question batches)."""
        if cycle <= 1:
            return Design.DESIGN_STAGES
        return Design.REENTRANT_DESIGN_STAGES

    QUESTION_DEFAULT_CONTRACT = (
        "Every default must be the NARROWEST-SCOPE answer: the one that adds the least work "
        "beyond what the intake explicitly asks for. For a yes/no question that would add, "
        "extend, include, enforce or automate something -- a test, a script, a CI or "
        'pipeline step, a hook, a comment, a tool -- the default is "No" unless the intake '
        "explicitly requires it. Do not propose scope beyond the intake: ask how to do what "
        "it asks, not what else could be done. The deliverable itself is never optional: "
        "narrowest means nothing beyond the intake, never less than it. A question about "
        "making, committing or applying the change the intake asks for, or about using "
        "something the intake itself provides (a script, a command, a check), defaults to "
        '"Yes" unless the intake itself says otherwise -- or, better, is not asked at all.'
    )

    """The rule both DESIGN providers state to their model, in one place so they cannot
drift. It is prose, and a model can ignore prose, so `DesignInterviewHandler` also
enforces it deterministically (`vibey.domain.engine.services.design_default_scope`)."""

    @staticmethod
    def build_question_batch(
        stage: DesignStage, questions: tuple[DesignQuestion, ...]
    ) -> QuestionBatch:
        if len(questions) > 4:
            raise ValueError("a design turn may ask at most 4 questions")
        if any(not question.default.strip() for question in questions):
            raise ValueError("every design question requires a proposed default")
        return QuestionBatch(stage=stage, questions=questions)

    @staticmethod
    def answer_questions(
        questions: Sequence[DesignQuestion], answers: Mapping[str, str], *, now: datetime
    ) -> tuple[DesignEvent, ...]:
        known = {question.question_id for question in questions}
        return tuple(
            DesignEvent(
                kind=EventKind.ANSWER_GIVEN,
                provenance=Provenance.TRUSTED,
                produced_at=now,
                payload={"item_id": question_id, "answer": answer},
            )
            for question_id, answer in answers.items()
            if question_id in known
        )

    @staticmethod
    def finalize_questions(
        questions: Sequence[DesignQuestion], *, answered_ids: frozenset[str], now: datetime
    ) -> tuple[DesignEvent, ...]:
        unanswered = tuple(q for q in questions if q.question_id not in answered_ids)
        if any(question.blocking for question in unanswered):
            raise ValueError("an unanswered blocking question cannot become an assumption")
        return tuple(
            DesignEvent(
                kind=EventKind.ASSUMPTION_STATED,
                provenance=Provenance.TRUSTED,
                produced_at=now,
                payload={
                    "item_id": question.question_id,
                    "text": question.default,
                    "question": question.text,
                },
            )
            for question in unanswered
        )

    @staticmethod
    def research_event(result: ResearchResult, *, now: datetime) -> DesignEvent:
        return DesignEvent(
            kind=EventKind.ARTIFACT_PRODUCED,
            provenance=Provenance.UNTRUSTED,
            produced_at=now,
            payload={"title": result.title, "source": result.source, "content": result.content},
        )

    @staticmethod
    def synthesizer_requirement(interviewers: Sequence[EngineId]) -> JobRequirement:
        if not interviewers:
            raise ValueError("at least one interviewer is required")
        counts = Counter(interviewers)
        majority = max(interviewers, key=lambda engine: counts[engine])
        return JobRequirement(effort=Effort.HIGH, excluded=frozenset({majority}))
