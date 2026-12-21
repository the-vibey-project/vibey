# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `StateKeySupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol, runtime_checkable


@runtime_checkable
class StateKeySupportInterface(Protocol):
    @staticmethod
    def run_security(argv: Sequence[str], stdin: str | None) -> tuple[int, str]:
        """Runs `security`. Module-level: it is the one seam the key store's tests replace."""
        ...
