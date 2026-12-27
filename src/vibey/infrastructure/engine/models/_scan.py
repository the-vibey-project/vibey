# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class _Scan:
    """What one pass over a TOML text found, by line: each table header (its line and its first
    key), the lines holding a comment, and the lines holding anything but space and comments."""

    headers: list[tuple[int, str]] = field(default_factory=list)
    comments: set[int] = field(default_factory=set)
    content: set[int] = field(default_factory=set)
