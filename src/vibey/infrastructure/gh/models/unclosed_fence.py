# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The seam for finding a Markdown fenced code block that never closes (vibey ADR-0016)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class UnclosedFence:
    """A fence that opened and was still open at the end of the document.

    `line` is 1-based; `marker` is the opening run exactly as written (three or more
    backticks or tildes), which is what a closing fence has to match.
    """

    line: int
    marker: str
