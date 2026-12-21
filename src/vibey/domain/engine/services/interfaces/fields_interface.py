# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `_Fields` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.test_outcome import TestOutcome


@runtime_checkable
class FieldsInterface(Protocol):
    def raw(self, key: str) -> object: ...

    def text(self, key: str) -> str: ...

    def integer(self, key: str) -> int: ...

    def number(self, key: str) -> float: ...

    def flag(self, key: str) -> bool: ...

    def items(self, key: str) -> list[object]: ...

    def strings(self, key: str) -> tuple[str, ...]: ...

    def uuid(self, key: str) -> UUID: ...

    def instant(self, key: str) -> datetime: ...

    def outcome(self, key: str) -> TestOutcome: ...

    def optional(self, key: str, read: Callable[[str], Any]) -> Any | None: ...
