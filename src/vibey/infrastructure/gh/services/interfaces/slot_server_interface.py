# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.interfaces.ollama_client_interface import (
        OllamaClientInterface,
    )


@runtime_checkable
class SlotServerInterface(Protocol):
    """The runner a sweep restarts at each concurrency, and restores afterwards."""

    def start(self, parallel: int) -> OllamaClientInterface:
        """Start serving with `parallel` slots and return a client once it answers."""
        ...

    def stop(self) -> None:
        """Stop whatever `start` started; safe to call when nothing is running."""
        ...

    def log_facts(self) -> dict[str, Any]:
        """What the server's own log says about the current run: slots, context per slot,
        KV cache sizes, model loads, truncations and context shifts."""
        ...
