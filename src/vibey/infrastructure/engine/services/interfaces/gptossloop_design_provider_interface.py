# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for the sovereign DESIGN provider.

Mirrors `vibey/infrastructure/engines/gptossloop_design.py` (ADR-0016). The runtime seam
the DESIGN handlers consume is `DesignProvider` in `application/interfaces/design.py`;
this declares it again beside the class, together with the refusal it owes a caller.
Interfaces declare; they never consume.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.models.design_event import DesignEvent
    from vibey.application.engine.models.design_stage import DesignStage
    from vibey.application.engine.models.research_result import ResearchResult
    from vibey.domain.engine.models.engine_id import EngineId


@runtime_checkable
class GptossloopDesignProviderInterface(Protocol):
    engine_id: EngineId | None

    async def batch(self, stage: DesignStage, prior_events: Sequence[DesignEvent]) -> Any: ...

    async def research(self, topic: str) -> ResearchResult:
        """A summary of operator-supplied evidence, or `SovereignResearchUnavailable`
        (vibey.domain.engine.errors) -- never a source the provider did not read."""
        ...

    async def synthesize(self, events: Sequence[DesignEvent]) -> Any: ...
