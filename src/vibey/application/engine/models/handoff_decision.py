# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.handoff_brief import HandoffBrief


@dataclass(frozen=True, slots=True)
class HandoffDecision:
    """Result of a wind-down or capacity rejection."""

    next_engine: EngineId
    reason: str
    handoff_brief: dict[str, object]
    wind_down_count: int
    verified_brief: HandoffBrief | None = None
    """The gate-verified HandoffBrief, when the caller ran the full
    no-loss pipeline (WindDownOrchestrator does). The dict field above is
    the legacy summary shape and stays for existing callers."""
