# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class DeviceProbeInterface(Protocol):
    """One platform's statement of its own hardware: what a fingerprint's machine half is."""

    def machine(self) -> dict[str, Any]:
        """`hardware`, `processor`, `memory_bytes`, `accelerator` and `os`; an unreadable
        field is empty or zero, never guessed."""
        ...
