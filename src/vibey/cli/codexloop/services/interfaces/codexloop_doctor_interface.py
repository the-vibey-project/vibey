# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `CodexloopDoctor` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class CodexloopDoctorInterface(Protocol):
    @staticmethod
    def doctor(ctx: Any, cwd: Path | None = ...) -> None:
        """Report auth mode, probe strategies, and other pre-flight gates."""
        ...
