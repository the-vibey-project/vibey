# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `HubEngine` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.cli.engine.services.interfaces.hub_engine_command_interface import (
        HubEngineCommandInterface,
    )


@runtime_checkable
class HubEngineInterface(Protocol):
    @classmethod
    def hub_engine(cls) -> HubEngineCommandInterface: ...

    @staticmethod
    def status(as_json: bool = ...) -> None:
        """Say whether the hub runs on this computer, and where. Exit 3 when it does not."""
        ...

    @staticmethod
    def start(timeout: float = ...) -> None:
        """Start the hub in the background if none runs. Closing a UI never stops it."""
        ...

    @staticmethod
    def stop(timeout: float = ...) -> None:
        """Stop the hub cleanly (SIGTERM). It is never forced."""
        ...
