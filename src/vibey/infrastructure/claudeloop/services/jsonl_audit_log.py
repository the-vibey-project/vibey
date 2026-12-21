# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Per-run JSONL audit log — the AuditLog port's real implementation."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from vibey.infrastructure.claudeloop.services.interfaces.jsonl_audit_log_interface import (
    JsonlAuditLogInterface,
)
from vibey.infrastructure.claudeloop.services.redact import Redact


class JsonlAuditLog(JsonlAuditLogInterface):
    def __init__(self, path: Path, *, run_id: str | None = None) -> None:
        self._path = path
        self._run_id = run_id
        self._session_id: str | None = None
        self._path.parent.mkdir(parents=True, exist_ok=True)

    def bind(self, *, run_id: str | None = None, session_id: str | None = None) -> None:
        if run_id is not None:
            self._run_id = run_id
        if session_id is not None:
            self._session_id = session_id

    def record(self, event_type: str, payload: dict[str, Any]) -> None:
        entry: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "event_type": event_type,
        }
        if self._run_id is not None:
            entry["run_id"] = self._run_id
        if self._session_id is not None:
            entry["session_id"] = self._session_id
        entry.update(payload)
        safe = Redact.redact(entry)
        with self._path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(safe, default=str) + "\n")
