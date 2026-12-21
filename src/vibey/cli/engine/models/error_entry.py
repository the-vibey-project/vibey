# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The seam of `cli/error_catalog.py` (ADR-0016). Interfaces declare; they never consume."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ErrorEntry:
    """One error in the catalog: a permanent code, and what an operator needs to act on it.

    `code` is None only for an abstract base class, which is never raised itself. `retired`
    marks an error vibey no longer raises whose code must still explain an old log line.
    """

    qualname: str
    title: str
    cause: str
    fix: str = ""
    code: str | None = None
    abstract: bool = False
    retired: bool = False
