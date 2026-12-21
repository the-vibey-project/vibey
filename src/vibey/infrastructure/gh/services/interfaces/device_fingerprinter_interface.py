# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class DeviceFingerprinterInterface(Protocol):
    """Names the device a calibration belongs to."""

    def fingerprint(self, model: str, context_window: int) -> Any:
        """The `DeviceFingerprint` of this machine, this runner and this model."""
        ...
