# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from uuid import UUID

from vibey.domain.engine.models.priority_action import PriorityAction
from vibey.domain.engine.models.priority_context import PriorityContext


@dataclass(frozen=True, slots=True)
class PriorityRefusal:
    """A refused reorder request, as the ledger records it. `job_id` is the job the
    request named -- which may not exist -- or None for an enqueue refused before the
    job was made."""

    context: PriorityContext
    job_id: UUID | None
    action: PriorityAction
    reason: str
