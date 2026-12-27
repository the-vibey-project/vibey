# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Serve` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.cli.engine.services.interfaces.deferred_hub_app_factory_interface import (
        DeferredHubAppFactoryInterface,
    )
    from vibey.cli.engine.services.interfaces.serve_command_interface import ServeCommandInterface


@runtime_checkable
class ServeInterface(Protocol):
    @classmethod
    def deferred_hub_app(cls) -> DeferredHubAppFactoryInterface: ...

    @classmethod
    def serve_instance(cls) -> ServeCommandInterface: ...

    @staticmethod
    def serve(host: str | None = ..., port: int | None = ..., openapi: bool = ...) -> None:
        """Serve the hub: the HTTP API `vibey mcp`, `vibey acp` and every other hub client reach, loopback by default."""
        ...
