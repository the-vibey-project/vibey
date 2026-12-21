# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class DeadLetterInterface(Protocol):
    """One message on a dead-letter queue, read without taking it off."""

    queue: str

    origin_queue: str

    reason: str

    body: str

    @property
    def identity(self) -> str:
        """Stable across reads: parking is idempotent by it."""
        ...

    def payload_object(self) -> dict[str, object] | None: ...
