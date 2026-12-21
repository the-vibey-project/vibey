# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `TurnOutcome` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class TurnOutcomeInterface(Protocol):
    @property
    def ok(self) -> bool: ...

    @property
    def wall_s(self) -> float: ...

    def as_dict(self) -> dict[str, Any]: ...
