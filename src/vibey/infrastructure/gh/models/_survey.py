# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from vibey.infrastructure.gh.models.pinned_use import PinnedUse


@dataclass
class _Survey:
    """What looking at every pin found: the moves, the pins left alone and the ones it could
    not check. `lines` is the report, in the order it is printed."""

    texts: dict[Path, str] = field(default_factory=dict)
    stale: list[tuple[PinnedUse, str]] = field(default_factory=list)
    held: list[PinnedUse] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    shas: dict[tuple[str, str], str] = field(default_factory=dict)
    lines: list[str] = field(default_factory=list)
