# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from pathlib import Path
from typing import Protocol, TypeVar, runtime_checkable

CommandT_contra = TypeVar("CommandT_contra", contravariant=True)


@runtime_checkable
class ControlInboxInterface(Protocol[CommandT_contra]):
    """Where an out-of-band command is dropped for a live run to pick up."""

    def enqueue(self, command: CommandT_contra) -> Path: ...
