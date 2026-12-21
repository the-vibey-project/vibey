# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.gh.models.change import Change


@dataclass(frozen=True)
class ChangeSet:
    """The classified range: changes in display order, plus what is counted and not listed."""

    changes: tuple[Change, ...] = ()
    noise: int = 0
    unread: int = 0
