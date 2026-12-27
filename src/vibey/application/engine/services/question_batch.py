# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from datetime import datetime

from vibey.application.engine.models.design_event import DesignEvent
from vibey.application.engine.models.design_question import DesignQuestion
from vibey.application.engine.models.design_stage import DesignStage
from vibey.application.engine.services.interfaces.question_batch_interface import (
    QuestionBatchInterface,
)
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.provenance import Provenance


@dataclass(frozen=True, slots=True)
class QuestionBatch(QuestionBatchInterface):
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
