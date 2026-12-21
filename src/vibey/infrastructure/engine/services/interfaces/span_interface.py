# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Span` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from datetime import timedelta
from typing import Protocol, runtime_checkable


@runtime_checkable
class SpanInterface(Protocol):
    @property
    def duration(self) -> timedelta: ...

    def set_attribute(self, key: str, value: object) -> None: ...

    def add_event(self, name: str, attributes: dict[str, object] | None = ...) -> None: ...

    def finish(self, status: str = ...) -> None: ...
