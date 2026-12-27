# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.infrastructure.engine.services.interfaces.ollama_json_transport_interface import (
    OllamaJsonTransportInterface,
)


@runtime_checkable
class UrllibOllamaTransportInterface(OllamaJsonTransportInterface, Protocol):
    """The stdlib HTTP transport used by the local chat client."""
