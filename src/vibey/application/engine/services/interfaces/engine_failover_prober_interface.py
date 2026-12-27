# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.engine_probe_outcome import EngineProbeOutcome


@runtime_checkable
class EngineFailoverProberInterface(Protocol):
    async def tick(self, project_id: UUID) -> EngineProbeOutcome:
        """One cheap look at the project's active failover: probe the exhausted engine when
        a probe is due, and hand back on an ok probe. Never raises."""
        ...
