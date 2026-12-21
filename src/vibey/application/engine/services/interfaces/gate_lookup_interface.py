# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.human_gate_record import HumanGateRecord


@runtime_checkable
class GateLookupInterface(Protocol):
    """Reads one gate by id, open or answered. The hub authorises an answer on the gate's
    kind through it (ADR-0067); a gate's kind is fixed when it is raised, so what this
    reads is what the answer acts on."""

    async def get(self, gate_id: UUID) -> HumanGateRecord | None: ...
