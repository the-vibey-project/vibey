# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Any, Protocol


class MessageProcessorInterface(Protocol):
    def process(self, payload: dict[str, Any]) -> None: ...

    def notify_failure(self, payload: dict[str, Any], error: Exception) -> None: ...
