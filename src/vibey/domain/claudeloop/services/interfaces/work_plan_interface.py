# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `WorkPlan` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.claudeloop.models.plan_item import PlanItem


@runtime_checkable
class WorkPlanInterface(Protocol):
    @property
    def has_items(self) -> bool: ...

    @property
    def remaining_items(self) -> tuple[PlanItem, ...]: ...

    @property
    def is_fully_done(self) -> bool: ...

    @staticmethod
    def parse(raw_text: str) -> WorkPlanInterface:
        """Parse a markdown plan. Checkbox lines (`- [ ] ...` / `- [x] ...`) become tracked items; a plan with no checkboxes is still valid (bare instructions), just with an empty items tuple."""
        ...

    def with_items_marked_done(self, done_texts: frozenset[str]) -> WorkPlanInterface:
        """Return a new WorkPlan with any item whose text is in `done_texts` marked done. Used to reconcile a structured-output verdict's `remaining_work` against the plan's own checklist between turns."""
        ...
