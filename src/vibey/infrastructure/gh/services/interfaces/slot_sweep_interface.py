# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SlotSweep` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class SlotSweepInterface(Protocol):
    def measure(self, parallel: int, num_ctx: int, segments: Sequence[Any]) -> dict[str, Any]: ...

    def clean(
        self, label: str, parallel: int, num_ctx: int, segments: Sequence[Any]
    ) -> dict[str, Any]:
        """A step measured while the production runner held nothing resident, or the step this very sweep already kept under `label`."""
        ...

    def run(
        self, segments: Sequence[Any], context_window: int, fingerprint: Mapping[str, Any]
    ) -> dict[str, Any]: ...
