# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Scaffold` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class ScaffoldInterface(Protocol):
    @staticmethod
    def list_templates(templates_root: Path | None = None) -> list[str]: ...

    @staticmethod
    def scaffold(
        name: str,
        out_dir: Path,
        variables: dict[str, str],
        templates_root: Path | None = None,
    ) -> Path: ...

    @staticmethod
    def main(argv: list[str] | None = ..., templates_root: Path | None = None) -> int: ...

    @staticmethod
    def main_azbootstrap(argv: list[str] | None = ...) -> int:
        """Deprecated ``azbootstrap`` console script (pre-4.0 name)."""
        ...
