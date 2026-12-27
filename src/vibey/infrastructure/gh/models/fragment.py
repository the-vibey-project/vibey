# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The seam for changelog fragments (vibey ADR-0016)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Fragment:
    """One changelog entry waiting to be folded in: `<slug>.<kind>.md` and what it says."""

    path: str
    slug: str
    kind: str
    text: str
