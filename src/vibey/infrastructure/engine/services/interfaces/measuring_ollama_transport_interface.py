# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `MeasuringOllamaTransport` offers; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.infrastructure.engine.services.interfaces.ollama_transport_interface import (
    OllamaTransportInterface,
)


@runtime_checkable
class MeasuringOllamaTransportInterface(OllamaTransportInterface, Protocol):
    """The Ollama transport, recording every call it carries."""
