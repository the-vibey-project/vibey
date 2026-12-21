# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DeterministicBriefProducer` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.gate_mode import GateMode
    from vibey.domain.engine.models.handoff_brief import HandoffBrief
    from vibey.domain.engine.models.violation import Violation


@runtime_checkable
class DeterministicBriefProducerInterface(Protocol):
    async def produce(
        self, *, attempt: int, mode: GateMode, violations: tuple[Violation, ...]
    ) -> HandoffBrief: ...
