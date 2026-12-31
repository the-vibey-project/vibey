# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DirectBuildRules` offers; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.acceptance_criterion import AcceptanceCriterion
    from vibey.domain.engine.models.check_choice import CheckChoice
    from vibey.domain.engine.models.work_item import WorkItem
    from vibey.domain.engine.services.interfaces.design_spec_interface import (
        DesignSpecInterface,
    )


@runtime_checkable
class DirectBuildRulesInterface(Protocol):
    def title(self, text: str) -> str:
        """The task's first line, short enough to name a work item."""
        ...

    def spec(self, text: str) -> DesignSpecInterface:
        """The smallest spec that says what was asked. Raises ValueError on an empty task, or
        one too long to be briefed whole."""
        ...

    def items(
        self, objective: str, criteria: Sequence[AcceptanceCriterion], choice: CheckChoice
    ) -> tuple[WorkItem, ...]:
        """The whole task as one work item."""
        ...

    def planned(
        self,
        objective: str,
        items: Sequence[WorkItem],
        criteria: Sequence[AcceptanceCriterion],
    ) -> tuple[DesignSpecInterface, tuple[WorkItem, ...]]:
        """A person's own plan and the spec it builds. Without criteria, each item gets one
        from its title."""
        ...
