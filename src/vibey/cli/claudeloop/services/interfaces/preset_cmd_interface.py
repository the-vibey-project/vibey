# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PresetCmd` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class PresetCmdInterface(Protocol):
    @staticmethod
    def preset_cmd(preset: str = ..., run_id: str | None = ...) -> None:
        """Queue a mid-run preset (model+effort) change at the next turn boundary."""
        ...
