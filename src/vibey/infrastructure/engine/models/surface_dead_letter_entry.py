# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True, kw_only=True)
class SurfaceDeadLetterEntry:
    """A request a surface lane gave up on, with its evidence, as it is written."""

    surface: str
    operation: str
    op_id: str
    request_id: str
    dedupe_key: str
    reason: str
    detail: str
    attempts: int
    delivery_count: int
    instance: str
    dead_lettered_at: datetime
    request: Mapping[str, object]
    retained: bool
