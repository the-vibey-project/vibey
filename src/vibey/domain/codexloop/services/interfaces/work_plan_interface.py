# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `WorkPlan` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class WorkPlanInterface(Protocol):
    @classmethod
    def parse(cls, text: str) -> WorkPlanInterface: ...

    @property
    def remaining_work(self) -> tuple[str, ...]: ...
