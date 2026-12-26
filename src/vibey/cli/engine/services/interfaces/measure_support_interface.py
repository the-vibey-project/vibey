# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `MeasureSupport` offers; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class MeasureSupportInterface(Protocol):
    @staticmethod
    def measure_show(
        kind: str | None = ...,
        name: str | None = ...,
        project: UUID | None = ...,
        limit: int = ...,
        as_json: bool = ...,
    ) -> None: ...

    @staticmethod
    def measure_ingest(log: list[Path] | None = ...) -> None: ...
