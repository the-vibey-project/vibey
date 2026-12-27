# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `InterviewSession` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.models.design_stage import DesignStage


@runtime_checkable
class InterviewSessionInterface(Protocol):
    @classmethod
    def start(cls) -> InterviewSessionInterface: ...

    @property
    def complete(self) -> bool: ...

    @property
    def stage(self) -> DesignStage: ...

    def advance(self) -> InterviewSessionInterface: ...
