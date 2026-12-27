# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The values `infrastructure/loops/` hands back (SP-LOOPS Task 7). Records with no behaviour, so no
seams of their own (ADR-0016)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class FetchResult:
    """What a fetcher put in its folder: the commit a git fetch checked out (None for a local
    folder), and the paths it left out (a symlink is never copied), relative to the tree."""

    commit: str | None
    left_out: tuple[str, ...]
