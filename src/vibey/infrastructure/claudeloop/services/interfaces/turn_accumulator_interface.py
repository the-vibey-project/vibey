# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.claudeloop.contracts.turn_outcome import TurnOutcome


@runtime_checkable
class TurnAccumulatorInterface(Protocol):
    @property
    def thinking_text(self) -> str: ...

    @property
    def tool_events(self) -> tuple[dict[str, object], ...]: ...

    def feed(self, message: object) -> None: ...

    def build(self) -> TurnOutcome: ...
