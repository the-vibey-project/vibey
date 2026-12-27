# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class HostHealthSummary:
    """The newest record, reduced to what the doctor prints."""

    measured_at: datetime
    host: str
    counts: dict[str, int]
    binding: str | None
    replace_by: str | None
    earliest: str | None
    latest: str | None
    warning: bool
    drivers: tuple[dict[str, Any], ...]
    hypotheses: tuple[str, ...] = ()
