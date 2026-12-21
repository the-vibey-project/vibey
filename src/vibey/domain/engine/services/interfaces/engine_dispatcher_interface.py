# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.candidate import Candidate
    from vibey.domain.engine.models.dispatch_load import DispatchLoad
    from vibey.domain.engine.models.dispatch_plan import DispatchPlan
    from vibey.domain.engine.models.slot_hold import SlotHold


@runtime_checkable
class EngineDispatcherInterface(Protocol):
    """Plans the candidates a selection may offer SWRR. Pure."""

    def plan(
        self, candidates: Sequence[Candidate], policy: Any, load: DispatchLoad
    ) -> DispatchPlan | SlotHold:
        """`singleton`: today's tier-first plan, exactly. `hybrid`: a free local slot
        first; a hold while overflow could follow and the job has not waited long
        enough; paid overflow once it has; otherwise today's plan."""
        ...
