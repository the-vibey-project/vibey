# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ModelTurnTally` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.model_turn_end import ModelTurnEnd
    from vibey.infrastructure.engine.models.model_turn_start import ModelTurnStart


@runtime_checkable
class ModelTurnTallyInterface(Protocol):
    def sent(self) -> None: ...

    def add(self, body: Mapping[str, object]) -> None: ...

    def end(self, start: ModelTurnStart, ended_at: datetime, error: str | None) -> ModelTurnEnd: ...
