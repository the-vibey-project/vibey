# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The inbox of one run."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class RunInboxInterface(Protocol):
    def write_prompt(self, text: str, *, now: bool) -> Path:
        """Queue a prompt, for now or for the next break; return the file written."""
        ...

    def write_stop(self) -> Path:
        """Ask the run to stop; return the file written."""
        ...
