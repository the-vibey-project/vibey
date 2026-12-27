# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.infrastructure.engine.services.interfaces.ollama_transport_interface import (
    OllamaTransportInterface,
)


@runtime_checkable
class OllamaJsonTransportInterface(OllamaTransportInterface, Protocol):
    """The chat transport plus a GET, which the loop's model runtime needs to ask Ollama
    which models are resident (ADR-0046 §4)."""

    async def get_json(self, url: str, *, timeout: int) -> dict[str, object]:
        """Raises ValueError for a non-HTTP(S) URL or a body that is not a JSON object."""
        ...
