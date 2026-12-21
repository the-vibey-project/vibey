# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `CanaryLedger` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class CanaryLedgerInterface(Protocol):
    @staticmethod
    def digest(value: Mapping[str, Any]) -> str: ...

    def read(self, path: Path) -> tuple[Mapping[str, Any], ...]: ...

    def append(self, path: Path, payload: Mapping[str, Any]) -> Mapping[str, Any]: ...
