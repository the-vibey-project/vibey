# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Loops` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.cli.engine.services.interfaces.loops_command_interface import LoopsCommandInterface
    from vibey.cli.engine.services.interfaces.loops_presenter_interface import (
        LoopsPresenterInterface,
    )


@runtime_checkable
class LoopsInterface(Protocol):
    @classmethod
    def loops_presenter(cls) -> LoopsPresenterInterface: ...

    @classmethod
    def loops(cls) -> LoopsCommandInterface: ...
