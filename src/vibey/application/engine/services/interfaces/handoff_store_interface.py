# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.contracts.handoff_envelope import HandoffEnvelope


@runtime_checkable
class HandoffStoreInterface(Protocol):
    """Persists verified handoff envelopes (data-model.md §3.7)."""

    async def record(self, envelope: HandoffEnvelope) -> UUID: ...
