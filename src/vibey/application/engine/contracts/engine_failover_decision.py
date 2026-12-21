# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.gate_result import GateResult
from vibey.domain.engine.models.handoff_brief import HandoffBrief
from vibey.domain.engine.models.job_requirement import JobRequirement


@dataclass(frozen=True, slots=True)
class EngineFailoverDecision:
    """What engine-level failover or handback decided (ADR-0070)."""

    result: str
    """`failed_over`, `already`, `not_capacity`, `parked` or `handed_back`."""
    next_engine: EngineId | None = None
    requirement: JobRequirement | None = None
    gate: GateResult | None = None
    brief: HandoffBrief | None = None
