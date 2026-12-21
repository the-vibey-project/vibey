# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class OperationEstimateInterface(Protocol):
    operation: str

    start: str

    stages: tuple[object, ...]

    verdict: str

    state: object

    duration: object

    payload_bytes: int

    model: str | None

    runner: str | None

    runner_read: bool

    offline: bool

    journal: Path | None

    def exit_code(self) -> int: ...

    def as_dict(self) -> dict[str, object]: ...

    def lines(self) -> tuple[str, ...]: ...
