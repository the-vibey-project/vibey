# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LoopRoutedChatClient` adds to the chat client's seam: the model it pins."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.infrastructure.engine.services.interfaces.ollama_chat_client_interface import (
    OllamaChatClientInterface,
)


@runtime_checkable
class LoopRoutedChatClientInterface(OllamaChatClientInterface, Protocol):
    @property
    def model_pin(self) -> str | None: ...
