# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PathSafety` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class PathSafetyInterface(Protocol):
    @staticmethod
    def sanitize_path_segment(value: str, *, empty_placeholder: str = ...) -> str:
        """Normalize a single filename / path segment."""
        ...

    @staticmethod
    def confine_to_root(raw: str | Path, *, allowed_root: str | Path) -> Path:
        """Resolve ``raw`` and assert it's under ``allowed_root``."""
        ...
