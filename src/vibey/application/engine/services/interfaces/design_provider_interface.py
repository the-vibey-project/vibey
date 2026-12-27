# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Phase 1 collaborators: interviewing, researching, and synthesising a spec."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.models.design_event import DesignEvent
    from vibey.application.engine.models.design_stage import DesignStage
    from vibey.application.engine.models.research_result import ResearchResult
    from vibey.domain.engine.models.engine_id import EngineId


@runtime_checkable
class DesignProviderInterface(Protocol):
    engine_id: EngineId | None

    async def batch(self, stage: DesignStage, prior_events: Sequence[DesignEvent]) -> Any: ...

    async def research(self, topic: str) -> ResearchResult: ...

    async def synthesize(self, events: Sequence[DesignEvent]) -> Any: ...
