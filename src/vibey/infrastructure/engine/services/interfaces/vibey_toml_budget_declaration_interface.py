# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `VibeyTomlBudgetDeclaration` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class VibeyTomlBudgetDeclarationInterface(Protocol):
    def read(self, path: Path) -> bool:
        """The declared value; `False` for a missing, unreadable or malformed file."""
        ...

    def write(self, path: Path, enabled: bool) -> None: ...

    def edit(self, text: str, enabled: bool) -> str: ...
