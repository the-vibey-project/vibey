# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from vibey.infrastructure.bootstrap.models.alert_severity import AlertSeverity


@dataclass
class AlertRecord:
    severity: AlertSeverity
    subject: str
    context: dict[str, Any]
    dedup_key: str
    first_seen: float
    last_seen: float
    count: int = 1
    sent_at: float | None = None
