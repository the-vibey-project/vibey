# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Turn a task, or a person's own plan, into what BUILD needs (pure)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from typing import Final

from vibey.domain.engine.models.acceptance_criterion import AcceptanceCriterion
from vibey.domain.engine.models.check_choice import CheckChoice
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.verification_spec import VerificationSpec
from vibey.domain.engine.models.work_item import WorkItem
from vibey.domain.engine.services.design_spec import DesignSpec
from vibey.domain.engine.services.interfaces.direct_build_rules_interface import (
    DirectBuildRulesInterface,
)


class DirectBuildRules(DirectBuildRulesInterface):
    MAX_TEXT_CHARS: Final = 12_000
    """The engine's brief is cut at 14,000 characters; a longer task would lose part of itself."""

    MAX_TITLE_CHARS: Final = 72

    ITEM_ID: Final = "task"

    def title(self, text: str) -> str:
        lines = text.strip().splitlines()
        first = lines[0].lstrip("# ").strip() if lines else ""
        if len(first) <= DirectBuildRules.MAX_TITLE_CHARS:
            return first
        return first[: DirectBuildRules.MAX_TITLE_CHARS - 1].rstrip() + "…"

    def spec(self, text: str) -> DesignSpec:
        objective = text.strip()
        if not objective:
            raise ValueError("there is no task to build")
        if len(objective) > DirectBuildRules.MAX_TEXT_CHARS:
            raise ValueError(
                f"the task is {len(objective)} characters and at most "
                f"{DirectBuildRules.MAX_TEXT_CHARS} can be handed to one session: give a plan "
                "(--plan), or leave out --build so DESIGN can split it"
            )
        return self._spec(objective, (self._criterion("AC-1", "the task above"),))

    def items(
        self, objective: str, criteria: Sequence[AcceptanceCriterion], choice: CheckChoice
    ) -> tuple[WorkItem, ...]:
        ids = tuple(criterion.criterion_id for criterion in criteria)
        return (
            WorkItem(
                item_id=DirectBuildRules.ITEM_ID,
                title=self.title(objective),
                acceptance_ids=ids,
                depends_on=(),
                est_effort=Effort.STANDARD,
                files_touched_hint=choice.files,
                verification=VerificationSpec(commands=choice.commands, criteria_checked=ids),
            ),
        )

    def planned(
        self,
        objective: str,
        items: Sequence[WorkItem],
        criteria: Sequence[AcceptanceCriterion],
    ) -> tuple[DesignSpec, tuple[WorkItem, ...]]:
        goal = objective.strip() or "; ".join(item.title for item in items)
        if criteria:
            return self._spec(goal, tuple(criteria)), tuple(items)
        made: list[AcceptanceCriterion] = []
        claimed: list[WorkItem] = []
        for number, item in enumerate(items, 1):
            criterion_id = f"AC-{number}"
            made.append(self._criterion(criterion_id, item.title))
            claimed.append(
                replace(
                    item,
                    acceptance_ids=(criterion_id,),
                    verification=replace(item.verification, criteria_checked=(criterion_id,)),
                )
            )
        return self._spec(goal, tuple(made)), tuple(claimed)

    @staticmethod
    def _criterion(criterion_id: str, what: str) -> AcceptanceCriterion:
        return AcceptanceCriterion(
            criterion_id=criterion_id,
            given="the repository as it is now",
            when="the verification commands run",
            then=f"{what} is done",
            fit="every verification command passes, and a test fails without the change",
        )

    @staticmethod
    def _spec(objective: str, criteria: tuple[AcceptanceCriterion, ...]) -> DesignSpec:
        return DesignSpec(
            objective=objective,
            constraints=(),
            non_goals=(),
            criteria=criteria,
            nfrs=(),
            walking_skeleton="the task itself",
        )
