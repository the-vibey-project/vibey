# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class _Chain:
    records: int = 0
    head: str | None = None
    latest: dict[tuple[str, str], str] = field(default_factory=dict)
