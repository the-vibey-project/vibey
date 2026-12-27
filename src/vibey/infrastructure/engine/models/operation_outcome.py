# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What became of one surface operation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from vibey.domain.engine.models.dead_letter_reason import DeadLetterReason
from vibey.domain.engine.models.reply_status import ReplyStatus


@dataclass(frozen=True, slots=True)
class OperationOutcome:
    """An exact account of one request: it claims no more than the operation did."""

    status: ReplyStatus
    result: object = None
    """The result in its wire form."""
    detail: str = ""
    attempts: int = 0
    dead_reason: DeadLetterReason | None = None
    """What a dead letter would say, when one is owed."""
    replayed: bool = False
    started_at: datetime | None = None
    finished_at: datetime | None = None
