# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.artifact_ref import ArtifactRef
from vibey.domain.engine.models.assumption_ref import AssumptionRef
from vibey.domain.engine.models.decision_ref import DecisionRef
from vibey.domain.engine.models.finding_ref import FindingRef
from vibey.domain.engine.models.question_ref import QuestionRef
from vibey.domain.engine.models.remaining_item import RemainingItem


@dataclass(frozen=True, slots=True)
class HandoffBrief:
    objective: str
    constraints: tuple[str, ...]
    decisions: tuple[DecisionRef, ...]
    assumptions: tuple[AssumptionRef, ...]
    done: tuple[str, ...]
    remaining: tuple[RemainingItem, ...]
    open_questions: tuple[QuestionRef, ...]
    open_findings: tuple[FindingRef, ...]
    artifacts: tuple[ArtifactRef, ...]
    invariants: tuple[str, ...]
    style_rules: tuple[str, ...]
    next_action: str
