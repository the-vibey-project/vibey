# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Exceptions` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ExceptionsInterface(Protocol):
    @staticmethod
    def is_unrecoverable(exc: BaseException) -> bool:
        """The consumer's classifier — single ``isinstance`` check."""
        ...

    @staticmethod
    def register_unrecoverable(*types: type[Exception]) -> None:
        """Extend ``DEFAULT_UNRECOVERABLE_TYPES`` at runtime."""
        ...
