# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The seam for the skip-marker guard (vibey ADR-0016)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CommitMessage:
    """One commit as the guard reads it: who wrote it and what it says."""

    sha: str
    author_name: str
    author_email: str
    message: str
