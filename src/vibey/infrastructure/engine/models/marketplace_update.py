# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from vibey.capabilities.runners.models.lock_entry import LockEntry
from vibey.infrastructure.engine.models.fetch_result import FetchResult


@dataclass(frozen=True, slots=True)
class MarketplaceUpdate:
    """One `marketplace update`: the entry written to the lock, the folder it pins, and what the
    fetch said."""

    entry: LockEntry
    root: Path
    fetched: FetchResult
