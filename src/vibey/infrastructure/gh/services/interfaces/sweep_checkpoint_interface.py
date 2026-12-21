# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class SweepCheckpointInterface(Protocol):
    """Where each completed step of one sweep is kept the moment it finishes, so a sweep
    that is interrupted -- a reboot, a killed session -- resumes rather than repeats."""

    def load(self, label: str) -> dict[str, Any] | None:
        """The step saved under `label` for this very sweep, or `None`."""
        ...

    def save(self, label: str, step: Mapping[str, Any]) -> None:
        """Keep a completed step, durably, before the sweep moves on."""
        ...
