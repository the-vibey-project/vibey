# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class SlotVerdictInterface(Protocol):
    """Judges a sweep's steps against the declared bounds."""

    bounds: Any

    def judge(self, evidence: Mapping[str, Any]) -> dict[str, Any]:
        """Per-step breaches, the stop reason, and the ideal number of concurrent runs."""
        ...
