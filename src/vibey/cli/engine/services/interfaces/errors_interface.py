# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Errors` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import AbstractContextManager
from typing import TYPE_CHECKING, NoReturn, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.cli.engine.services.interfaces.error_catalog_interface import ErrorCatalogInterface
    from vibey.domain.engine.models.vibey_error import VibeyError


@runtime_checkable
class ErrorsInterface(Protocol):
    @staticmethod
    def render(exc: VibeyError, catalog: ErrorCatalogInterface | None = ...) -> str: ...

    @staticmethod
    def guarded(*, traceback: bool) -> AbstractContextManager[None]:
        """`guard()`, or nothing at all when the caller asked to see the Python traceback."""
        ...

    @staticmethod
    def fail(exc: VibeyError) -> NoReturn: ...

    @staticmethod
    def guard() -> Iterator[None]:
        """Render VibeyError as a message; let anything else keep its traceback."""
        ...
