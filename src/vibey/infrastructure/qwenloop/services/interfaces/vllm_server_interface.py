# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.infrastructure.qwenloop.services.interfaces.open_ai_server_interface import (
    OpenAiServerInterface,
)


@runtime_checkable
class VllmServerInterface(OpenAiServerInterface, Protocol):
    """The vLLM managed-server specialization."""
