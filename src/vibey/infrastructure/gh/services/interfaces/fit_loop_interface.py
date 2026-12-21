# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.fit import Fit
    from vibey.infrastructure.gh.models.machine import Machine
    from vibey.infrastructure.gh.models.model import Model


@runtime_checkable
class FitLoopInterface(Protocol):
    @staticmethod
    def default_journal(environ: Mapping[str, str] | None = ...) -> Path: ...

    def replay(self) -> int: ...

    def observe(self, payload_bytes: int, elapsed_s: float, concurrent: int) -> None: ...

    @property
    def estimate(self, *args: object, **kwargs: object) -> object: ...

    @property
    def decisions(self) -> Sequence[object]: ...

    def admit(
        self,
        *,
        payload_bytes: int,
        deadline_s: float,
        queue_depth: int = ...,
        machine: Machine | None = ...,
        model: Model | None | object = ...,
    ) -> Fit: ...

    def recommendation(self) -> object: ...
