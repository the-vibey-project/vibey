# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.gh.models.change_set import ChangeSet


@dataclass(frozen=True)
class ReleaseNotes:
    """A version's changelog section, and the version the section after it names."""

    changes: ChangeSet
    previous_version: str | None
