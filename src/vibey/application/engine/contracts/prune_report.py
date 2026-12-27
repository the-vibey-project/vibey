# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class PruneReport:
    """What `snapshots prune` removed, and what it would not touch and why."""

    removed: tuple[Path, ...]
    refused: tuple[tuple[Path, str], ...]
