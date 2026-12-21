# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.pipeline_verdict import PipelineVerdict


@runtime_checkable
class OperationEstimateInterface(Protocol):
    operation: str

    start: str

    stages: tuple[object, ...]

    verdict: PipelineVerdict

    state: object

    duration: object

    payload_bytes: int

    model: str | None

    runner: str | None

    runner_read: bool

    offline: bool

    journal: Path | None

    @property
    def exit_code(self) -> int: ...

    def as_dict(self) -> dict[str, object]: ...

    def lines(self) -> tuple[str, ...]: ...
