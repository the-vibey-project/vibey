# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class SlotEvidenceStoreInterface(Protocol):
    """Where a device's calibration evidence, and requests for a new one, are kept."""

    def read(self, key: str) -> dict[str, Any] | None:
        """The evidence recorded for fingerprint `key`, or `None`."""
        ...

    def write(self, evidence: Mapping[str, Any]) -> Any:
        """Record `evidence` under its own fingerprint key; returns where it went."""
        ...

    def request(self, key: str, reason: str) -> Any:
        """Ask for a calibration of fingerprint `key` (idempotent); returns the request's path."""
        ...

    def requested(self, key: str) -> bool:
        """Whether a calibration of fingerprint `key` has been asked for and not yet made."""
        ...
