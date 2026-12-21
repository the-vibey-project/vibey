# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Any, Protocol


class SbReceiverProtocolInterface(Protocol):
    def complete_message(self, msg: Any) -> None: ...

    def abandon_message(self, msg: Any) -> None: ...

    def dead_letter_message(self, msg: Any, *, reason: str, error_description: str) -> None: ...
