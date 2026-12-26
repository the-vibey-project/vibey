# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `BranchTracer` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

import dis
import types
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import IO, Any, Protocol, runtime_checkable


@runtime_checkable
class BranchTracerInterface(Protocol):
    @staticmethod
    def branch_logging_problems(
        paths: list[Path],
        *,
        instructions: Callable[[types.CodeType], Iterable[dis.Instruction]] | None = ...,
    ) -> list[str]:
        """Return Python sources whose branches cannot be represented by this tracer."""
        ...

    @staticmethod
    def enable(
        *,
        stream: IO[str] | None = ...,
        roots: tuple[Path, ...] | None = ...,
        interpreter: Any = ...,
        threads: Any = ...,
    ) -> BranchTracerInterface | None:
        """Enable tracing when requested, returning the active tracer for inspection."""
        ...

    @staticmethod
    def disable() -> None:
        """Disable branch tracing and close only a stream opened by this module."""
        ...
