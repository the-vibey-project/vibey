# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import threading
from collections import deque
from dataclasses import dataclass, field

from vibey.infrastructure.bootstrap.models.alert_record import AlertRecord
from vibey.infrastructure.bootstrap.services.interfaces.alert_sender_interface import (
    AlertSenderInterface,
)


@dataclass
class _DispatcherState:
    sender: AlertSenderInterface | None = None
    recipients: list[str] = field(default_factory=list)
    dedup: dict[str, AlertRecord] = field(default_factory=dict)
    pending_digest: list[AlertRecord] = field(default_factory=list)
    sent_timestamps: deque[float] = field(default_factory=deque)
    error_history: dict[str, deque[float]] = field(default_factory=dict)
    lock: threading.Lock = field(default_factory=threading.Lock)
