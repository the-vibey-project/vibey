# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Validation` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.bootstrap.contracts.message_schema import MessageSchema


@runtime_checkable
class ValidationInterface(Protocol):
    @staticmethod
    def validate_message(
        payload: Any, schema: MessageSchema, *, raise_unrecoverable: bool = ...
    ) -> dict[str, Any]:
        """Validate ``payload`` against ``schema``. Returns the dict on success."""
        ...

    @staticmethod
    def queue_message_schema(
        *,
        required_fields: Iterable[str] = ...,
        path_field: str | None = ...,
        path_required_prefix: str | None = ...,
        counter_namespace: str = ...,
    ) -> MessageSchema:
        """Build a sensible MessageSchema for the common consumer case."""
        ...
