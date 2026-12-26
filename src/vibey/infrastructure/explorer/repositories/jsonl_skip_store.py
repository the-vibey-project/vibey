# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The skip registry as an append-only file of sorted-key JSON lines."""

from __future__ import annotations

import json
from datetime import datetime
from typing import TYPE_CHECKING

from vibey.domain.explorer.models.skip_record import SkipRecord
from vibey.infrastructure.explorer.repositories.interfaces.jsonl_skip_store_interface import (
    JsonlSkipStoreInterface,
)

if TYPE_CHECKING:
    from pathlib import Path


class JsonlSkipStore(JsonlSkipStoreInterface):
    """Read whole on every lookup, so another writer's skips are seen at once."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def append(self, record: SkipRecord) -> None:
        line = json.dumps(
            {
                "repository": record.repository,
                "reason": record.reason,
                "recorded_at": record.recorded_at.isoformat(),
                "source_url": record.source_url,
            },
            sort_keys=True,
        )
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._path.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")

    def get(self, repository: str) -> SkipRecord | None:
        wanted = repository.casefold()
        if not self._path.exists():
            return None
        lines = self._path.read_text(encoding="utf-8").splitlines()
        for number, line in enumerate(lines, start=1):
            record = self._record(number, line)
            if record.repository.casefold() == wanted:
                return record
        return None

    @staticmethod
    def _record(number: int, line: str) -> SkipRecord:
        broken = f"skip registry line {number} is not a skip record"
        try:
            found = json.loads(line)
            fields = [found[k] for k in ("repository", "reason", "recorded_at", "source_url")]
            if not all(isinstance(value, str) for value in fields):
                raise ValueError(broken)
            repository, reason, recorded_at, source_url = fields
            return SkipRecord(repository, reason, datetime.fromisoformat(recorded_at), source_url)
        except (ValueError, KeyError, TypeError) as error:
            raise ValueError(broken) from error
