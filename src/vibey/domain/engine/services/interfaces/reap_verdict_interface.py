# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ReapVerdict` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol, runtime_checkable


@runtime_checkable
class ReapVerdictInterface(Protocol):
    @property
    def sighting(self) -> tuple[str, str, str, str, str]:
        """The key a sighting is recorded under, once, whichever process sees it."""
        ...

    def payload(self) -> dict[str, object]:
        """The ledger payload: object, condition, measured value, threshold, action."""
        ...

    @classmethod
    def from_payload(cls, payload: Mapping[str, object]) -> ReapVerdictInterface:
        """The verdict a `QueueReaped` event recorded. Raises ValueError on a payload no vibey wrote; an event written before `source` and `episode` existed reads as a broker sighting with no episode."""
        ...

    def cleared(self) -> ReapVerdictInterface:
        """The record that closes this sighting: same key, nothing measured now."""
        ...
