# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Any, Protocol


class SbRepoProtocolInterface(Protocol):
    def peek_dead_letter_messages(self, max_count: int) -> list[dict[str, Any]]: ...
