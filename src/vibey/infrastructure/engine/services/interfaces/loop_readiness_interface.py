# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Mapping

    from vibey.domain.engine.models.loop import Loop


@runtime_checkable
class LoopReadinessInterface(Protocol):
    """Whether anything on a loop is consuming, without sending it anything."""

    async def unready_reason(
        self, loop_id: Loop, seats: Mapping[str, str], model: str
    ) -> str | None:
        """Why a run pinned to `model` would not be answered, or None when it would be.
        `seats` maps each declared seat's slug to the model it carries."""
        ...
