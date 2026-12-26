# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PayloadRedactor` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol, runtime_checkable


@runtime_checkable
class PayloadRedactorInterface(Protocol):
    def redact(self, payload: Mapping[str, object]) -> dict[str, object]:
        """A copy of `payload` with every credential and private detail replaced. Pure: no I/O."""
        ...

    @classmethod
    def payload_redactor(cls) -> PayloadRedactorInterface: ...
