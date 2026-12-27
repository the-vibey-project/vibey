# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Classify` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.codexloop.models.turn_signals import TurnSignals


@runtime_checkable
class ClassifyInterface(Protocol):
    @staticmethod
    def classify(signals: TurnSignals) -> Any:
        """Map turn signals to a capacity state using the documented ladder."""
        ...
