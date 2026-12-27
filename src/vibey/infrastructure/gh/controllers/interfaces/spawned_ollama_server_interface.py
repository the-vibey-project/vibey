# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SpawnedOllamaServer` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.interfaces.ollama_client_interface import (
        OllamaClientInterface,
    )


@runtime_checkable
class SpawnedOllamaServerInterface(Protocol):
    def settings(self, parallel: int) -> dict[str, str]:
        """The `OLLAMA_*` settings a start at `parallel` slots uses -- recorded as evidence."""
        ...

    def start(self, parallel: int) -> OllamaClientInterface: ...

    def stop(self) -> None: ...

    def log_facts(self) -> dict[str, Any]: ...
