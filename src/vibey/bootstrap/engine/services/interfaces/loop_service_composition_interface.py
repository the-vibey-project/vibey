# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The loop service composition seam. Interfaces declare; they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.loop import Loop
    from vibey.infrastructure.engine.models.loop_service_role import LoopServiceRole
    from vibey.infrastructure.engine.services.interfaces.loop_service_process_interface import (
        LoopServiceProcessInterface,
    )


@runtime_checkable
class LoopServiceCompositionInterface(Protocol):
    """Composes one loop-service process and owns its broker connection."""

    async def build(
        self,
        *,
        loop_id: Loop,
        role: LoopServiceRole,
        seats: Sequence[str],
        capacity: int | None,
    ) -> LoopServiceProcessInterface:
        """The process for one role. Bad usage is a ValueError and a missing AMQP URL is
        LoopServiceNotConfigured, both raised before the broker is used."""
        ...

    def grace_seconds(self, loop_id: Loop) -> float:
        """How long a drain gives a running session before it is superseded."""
        ...

    async def aclose(self) -> None:
        """Release the broker connection the built process used."""
        ...
