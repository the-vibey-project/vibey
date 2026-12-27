# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class ForecastBillingLocationInterface(Protocol):
    """Where vibey-gh forecast reads the billing ledger of one repository."""

    def resolve(self, repo_path: Path) -> Path:
        """The forecast's billing ledger for the repository that holds `repo_path`."""
        ...
