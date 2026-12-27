# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.infrastructure.bootstrap.models.unrecoverable_error import UnrecoverableError
from vibey.infrastructure.bootstrap.services.interfaces.exceptions_interface import (
    ExceptionsInterface,
)


class Exceptions(ExceptionsInterface):
    """Project-neutral exception hierarchy for pipelined applications.

    Distinct from :mod:`vibey.infrastructure.bootstrap.models.exceptions` (which carries the v1
    ``RepositoryError`` family for config-source failures). This module's tree
    gives consumers an ``is_unrecoverable(exc)`` classifier so the Service Bus
    consumer wrapper can route failures to dead-letter vs abandon without
    hard-coding project-specific exception types.
    """

    DEFAULT_UNRECOVERABLE_TYPES: tuple[type[Exception], ...] = (UnrecoverableError,)

    @staticmethod
    def is_unrecoverable(exc: BaseException) -> bool:
        """The consumer's classifier — single ``isinstance`` check."""
        return isinstance(exc, Exceptions.DEFAULT_UNRECOVERABLE_TYPES)

    @staticmethod
    def register_unrecoverable(*types: type[Exception]) -> None:
        """Extend ``DEFAULT_UNRECOVERABLE_TYPES`` at runtime.

        Useful when the "unrecoverable" type lives in a third-party SDK and can't
        be made to inherit from :class:`UnrecoverableError` directly.
        """
        pass
        new = list(Exceptions.DEFAULT_UNRECOVERABLE_TYPES)
        for t in types:
            if isinstance(t, type) and issubclass(t, BaseException) and t not in new:
                new.append(t)
        Exceptions.DEFAULT_UNRECOVERABLE_TYPES = tuple(new)
