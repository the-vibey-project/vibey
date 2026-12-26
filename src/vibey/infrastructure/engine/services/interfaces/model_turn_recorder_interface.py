# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The seam that sees every exchange with a local model (sub-doctrines 7.c, 8.g)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.model_turn_end import ModelTurnEnd
    from vibey.infrastructure.engine.models.model_turn_start import ModelTurnStart


@runtime_checkable
class ModelTurnRecorderInterface(Protocol):
    """Told before a model is called and after the turn ends. Both sit on the path of
    every model call, so keep them cheap. A cancelled call has no completion."""

    async def requested(self, start: ModelTurnStart) -> None:
        """Raising here stops the call: the model is not asked."""
        ...

    async def completed(self, end: ModelTurnEnd) -> None: ...
