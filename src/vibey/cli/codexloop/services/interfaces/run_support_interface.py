# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `RunSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class RunSupportInterface(Protocol):
    @staticmethod
    async def run(
        plan: Path = ...,
        run_id: str | None = ...,
        transport: str = ...,
        model: str | None = ...,
        max_turns: int | None = ...,
        max_wait: str | None = ...,
        network_access: bool | None = ...,
        stream_ui: bool = ...,
    ) -> object:
        """Drive a new autonomous run from a markdown work plan."""
        ...
