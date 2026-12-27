# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Gates` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.cli.engine.services.interfaces.gates_command_interface import GatesCommandInterface
    from vibey.cli.engine.services.interfaces.gates_presenter_interface import (
        GatesPresenterInterface,
    )


@runtime_checkable
class GatesInterface(Protocol):
    @classmethod
    def gates_presenter(cls) -> GatesPresenterInterface: ...

    @classmethod
    def gates(cls) -> GatesCommandInterface: ...
