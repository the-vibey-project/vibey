# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `RunnerConfig` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class RunnerConfigInterface(Protocol):
    @staticmethod
    def load_config(
        *,
        cwd: Path | None = ...,
        home: Path | None = ...,
        environ: Mapping[str, str] | None = ...,
        flags: Mapping[str, object] | None = ...,
    ) -> RunnerConfigInterface: ...
