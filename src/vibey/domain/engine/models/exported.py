# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.engine.services.snapshot import Snapshot


@dataclass(frozen=True)
class Exported:
    """A snapshot carried to another database, with the commit it was last synced with."""

    snapshot: Snapshot
    remote: str
    base: str | None
