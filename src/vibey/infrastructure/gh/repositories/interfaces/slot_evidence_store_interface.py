# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SlotEvidenceStore` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class SlotEvidenceStoreInterface(Protocol):
    @staticmethod
    def resolve(declared: str = ..., environ: Mapping[str, str] | None = ...) -> Path: ...

    def path(self, key: str) -> Path: ...

    def read(self, key: str) -> dict[str, Any] | None: ...

    def write(self, evidence: Mapping[str, Any]) -> Path: ...

    def request(self, key: str, reason: str) -> Path: ...

    def requested(self, key: str) -> bool: ...
