# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.verification_spec import VerificationSpec


@dataclass(frozen=True, slots=True)
class WorkItem:
    item_id: str
    title: str
    acceptance_ids: tuple[str, ...]
    depends_on: tuple[str, ...]
    est_effort: Effort
    files_touched_hint: tuple[str, ...]
    verification: VerificationSpec
    # The feature set this item belongs to, named by whoever planned it (ADR-0092). Items the
    # plan lists consecutively under one name form one named epic; empty groups by position.
    epic: str = ""
    # Why vibey added each dependency it added: (item id, the shared file or "walking
    # skeleton"). A dependency absent here is the planner's own.
    depends_why: tuple[tuple[str, str], ...] = ()
