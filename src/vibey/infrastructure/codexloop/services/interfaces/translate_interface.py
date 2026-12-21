# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Translate` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.codexloop.models.turn_signals import TurnSignals


@runtime_checkable
class TranslateInterface(Protocol):
    @staticmethod
    def to_turn_signals(
        events: Iterable[Any | None], *, exit_code: int, stderr_tail: str, now: datetime
    ) -> TurnSignals:
        """Fold a parsed event stream plus process result into classification signals."""
        ...
