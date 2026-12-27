# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The append-only event ledger, per phase, plus the handoff brief producer."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.gate_mode import GateMode
    from vibey.domain.engine.models.handoff_brief import HandoffBrief
    from vibey.domain.engine.models.violation import Violation


@runtime_checkable
class BriefProducerInterface(Protocol):
    """A brief producer is a job, not a method call (handoff-protocol.md
    §6.5): the outgoing engine, the incoming engine, any healthy engine, or
    vibey's own deterministic template can all fill this role."""

    async def produce(
        self, *, attempt: int, mode: GateMode, violations: tuple[Violation, ...]
    ) -> HandoffBrief: ...
