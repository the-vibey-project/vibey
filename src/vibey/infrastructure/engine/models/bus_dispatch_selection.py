# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
from pathlib import Path


class BusDispatchSelection:
    """Load a measured local winner for `auto` mode."""

    VALID = frozenset({"singleton", "multiplexer", "hybrid"})

    @classmethod
    def from_cache(cls, path: Path) -> str | None:
        try:
            winner = json.loads(path.read_text(encoding="utf-8")).get("winner")
        except (OSError, TypeError, ValueError):
            return None
        return winner if winner in cls.VALID else None
