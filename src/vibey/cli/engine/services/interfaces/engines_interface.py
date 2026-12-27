# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Engines` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.cli.engine.services.interfaces.engines_command_interface import (
        EnginesCommandInterface,
    )
    from vibey.cli.engine.services.interfaces.engines_presenter_interface import (
        EnginesPresenterInterface,
    )


@runtime_checkable
class EnginesInterface(Protocol):
    @classmethod
    def engines_presenter(cls) -> EnginesPresenterInterface: ...

    @classmethod
    def engines(cls) -> EnginesCommandInterface: ...
