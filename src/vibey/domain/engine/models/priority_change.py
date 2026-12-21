# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from uuid import UUID

from vibey.domain.engine.models.moved_job import MovedJob
from vibey.domain.engine.models.priority_action import PriorityAction


@dataclass(frozen=True, slots=True)
class PriorityChange:
    """What a bump or an un-bump did. Nothing moved means nothing changed; the request
    is recorded all the same (contract item 5)."""

    action: PriorityAction
    requested_by: str
    target: UUID
    moved: tuple[MovedJob, ...]
    kept: tuple[UUID, ...] = ()
    named: bool = False
    note: str = ""
    """Why nothing moved, when nothing did."""
    swept: tuple[MovedJob, ...] = ()
    """Lane members the lane no longer derived, cleared by this request (finding: a
    named job cancelled or failed with its dependencies unfinished)."""
    skipped: tuple[UUID, ...] = ()
    """Jobs left in the lane because their phase is one this vibey does not know."""

    @property
    def changed(self) -> bool:
        return bool(self.moved) or self.named
