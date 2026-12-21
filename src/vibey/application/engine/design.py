# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Phase 1 DESIGN protocol primitives.

The application owns interactive turn-taking. Engines may propose the question
wording, but this module enforces the seven-stage order, bounded batches,
defaults, ledger lifecycle, untrusted research provenance, and the independent
synthesizer constraint.
"""

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from vibey.domain.engine.effort import Effort
from vibey.domain.engine.engine import EngineId, JobRequirement
from vibey.domain.engine.ledger import EventKind, Provenance


class DesignStage(StrEnum):
    CONTEXT_FREE = "context_free"
    JOB_STORY = "job_story"
    LADDERING = "laddering"
    EXAMPLE_MAPPING = "example_mapping"
    WALKING_SKELETON = "walking_skeleton"
    NFR_PLANGUAGE = "nfr_planguage"
    PREMORTEM = "premortem"


DESIGN_STAGES = tuple(DesignStage)

REENTRANT_DESIGN_STAGES: tuple[DesignStage, ...] = (
    DesignStage.EXAMPLE_MAPPING,
    DesignStage.WALKING_SKELETON,
    DesignStage.NFR_PLANGUAGE,
    DesignStage.PREMORTEM,
)


def stages_for_cycle(cycle: int) -> tuple[DesignStage, ...]:
    """Cycle 1 runs the full 7-stage elicitation. Cycle > 1 is a re-entrant
    design scoped to specific findings driving loop-back (<= 5 question batches)."""
    if cycle <= 1:
        return DESIGN_STAGES
    return REENTRANT_DESIGN_STAGES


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
enforces it deterministically (`vibey.domain.engine.design_default_scope`)."""


@dataclass(frozen=True, slots=True)
class DesignQuestion:
    question_id: str
    text: str
    default: str
    blocking: bool
    #: The model's own default, kept when the declared one was narrowed; None otherwise.
    model_default: str | None = None
    #: Why the default was narrowed, when it was.
    default_reason: str | None = None


@dataclass(frozen=True, slots=True)
class DesignEvent:
    kind: EventKind
    provenance: Provenance
    produced_at: datetime
    payload: Mapping[str, object]


@dataclass(frozen=True, slots=True)
class QuestionBatch:
    stage: DesignStage
    questions: tuple[DesignQuestion, ...]

    def events(self, *, now: datetime, cycle: int = 1) -> tuple[DesignEvent, ...]:
        return tuple(
            DesignEvent(
                kind=EventKind.QUESTION_ASKED,
                provenance=Provenance.AGENT,
                produced_at=now,
                payload=self._payload(question, cycle=cycle),
            )
            for question in self.questions
        )

    def _payload(self, question: DesignQuestion, *, cycle: int) -> dict[str, object]:
        """A QuestionAsked payload. A narrowed default carries the model's own beside
        it -- the ledger is append-only, so what the model proposed is recorded here,
        once, or never."""
        payload: dict[str, object] = {
            "item_id": question.question_id,
            "text": question.text,
            "default": question.default,
            "blocking": question.blocking,
            "stage": self.stage.value,
            "cycle": cycle,
        }
        if question.model_default is not None:
            payload["model_default"] = question.model_default
            payload["default_reason"] = question.default_reason
        return payload


def build_question_batch(
    stage: DesignStage, questions: tuple[DesignQuestion, ...]
) -> QuestionBatch:
    if len(questions) > 4:
        raise ValueError("a design turn may ask at most 4 questions")
    if any(not question.default.strip() for question in questions):
        raise ValueError("every design question requires a proposed default")
    return QuestionBatch(stage=stage, questions=questions)


@dataclass(frozen=True, slots=True)
class InterviewSession:
    stage_index: int

    @classmethod
    def start(cls) -> "InterviewSession":
        return cls(stage_index=0)

    @property
    def complete(self) -> bool:
        return self.stage_index == len(DESIGN_STAGES)

    @property
    def stage(self) -> DesignStage:
        if self.complete:
            raise ValueError("the interview is complete")
        return DESIGN_STAGES[self.stage_index]

    def advance(self) -> "InterviewSession":
        if self.complete:
            raise ValueError("the interview is complete")
        return InterviewSession(stage_index=self.stage_index + 1)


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


@dataclass(frozen=True, slots=True)
class ResearchResult:
    title: str
    source: str
    content: str


def research_event(result: ResearchResult, *, now: datetime) -> DesignEvent:
    return DesignEvent(
        kind=EventKind.ARTIFACT_PRODUCED,
        provenance=Provenance.UNTRUSTED,
        produced_at=now,
        payload={"title": result.title, "source": result.source, "content": result.content},
    )


def synthesizer_requirement(interviewers: Sequence[EngineId]) -> JobRequirement:
    if not interviewers:
        raise ValueError("at least one interviewer is required")
    counts = Counter(interviewers)
    majority = max(interviewers, key=lambda engine: counts[engine])
    return JobRequirement(effort=Effort.HIGH, excluded=frozenset({majority}))
