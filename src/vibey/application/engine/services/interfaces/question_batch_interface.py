# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `QuestionBatch` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.models.design_event import DesignEvent


@runtime_checkable
class QuestionBatchInterface(Protocol):
    def events(self, *, now: datetime, cycle: int = ...) -> tuple[DesignEvent, ...]: ...
