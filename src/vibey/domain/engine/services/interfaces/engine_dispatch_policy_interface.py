# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts behind hybrid engine dispatch (ADR-0079).

Mirrors `vibey/domain/engine_dispatch.py` (ADR-0016). Interfaces declare; they never consume.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.engine_id import EngineId
    from vibey.domain.engine.models.engine_tier import EngineTier


@runtime_checkable
class EngineDispatchPolicyInterface(Protocol):
    """The resolved policy one selection runs under."""

    def slots_for(self, engine_id: EngineId, tier: EngineTier) -> int:
        """The engine's declared concurrent slots, or its tier's default."""
        ...
