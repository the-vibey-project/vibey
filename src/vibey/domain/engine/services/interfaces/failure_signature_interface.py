# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `FailureSignature` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol, runtime_checkable


@runtime_checkable
class FailureSignatureInterface(Protocol):
    def payload(self) -> dict[str, object]: ...

    @classmethod
    def from_payload(cls, payload: Mapping[str, object]) -> FailureSignatureInterface | None:
        """The signature a `JobFailed` event recorded, or None for a payload no vibey wrote as one: such a record is skipped, never guessed at."""
        ...
