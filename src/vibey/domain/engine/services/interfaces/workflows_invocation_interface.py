# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol, runtime_checkable


@runtime_checkable
class WorkflowsInvocationInterface(Protocol):
    """Reads `-w`/`--workflows` out of vibey's leading global options."""

    def split(self, argv: Sequence[str]) -> tuple[bool, tuple[str, ...]]:
        """Whether the command line asks for the workflows, and the command line without
        the flag."""
        ...
