# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class SlotGateInterface(Protocol):
    """Decides how many runs of one local model may run at once on this device."""

    def decide(self, declared: int | str, fingerprint: Any, evidence: Any) -> Any:
        """A `SlotDecision`: the number, why, and whether a calibration must be asked for."""
        ...
