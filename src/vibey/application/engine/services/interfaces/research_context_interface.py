# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ResearchContext` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.models.design_event import DesignEvent


@runtime_checkable
class ResearchContextInterface(Protocol):
    @staticmethod
    def research_context(events: Sequence[DesignEvent]) -> str:
        """The project's objective in one sentence, or '' when the ledger has no intake."""
        ...
