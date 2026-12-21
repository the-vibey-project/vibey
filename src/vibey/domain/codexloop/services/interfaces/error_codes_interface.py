# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ErrorCodes` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.codexloop.models.error_class import ErrorClass


@runtime_checkable
class ErrorCodesInterface(Protocol):
    @staticmethod
    def classify_code(code: str | None, type_: str | None) -> ErrorClass:
        """Map an OpenAI/Codex ``error.code`` / ``error.type`` to an :class:`ErrorClass`."""
        ...
