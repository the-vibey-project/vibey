# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `JsonlWireLog` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class JsonlWireLogInterface(Protocol):
    @property
    def path(self) -> Path: ...

    def request(self, call: str, attempt: int, url: str, payload: Mapping[str, object]) -> None: ...

    def chunk(self, call: str, attempt: int, *, content: str, thinking: str) -> None: ...

    def response(
        self, call: str, attempt: int, body: Mapping[str, object], elapsed_seconds: float
    ) -> None: ...

    def error(
        self, call: str, attempt: int, error: BaseException, elapsed_seconds: float
    ) -> None: ...
