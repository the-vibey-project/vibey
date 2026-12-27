# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any


@dataclass
class OutboxMessage:
    id: str
    idempotency_key: str
    payload: dict[str, Any]
    status: str
    attempt_count: int
    last_error: str | None
    created_at: datetime
    sent_at: datetime | None
