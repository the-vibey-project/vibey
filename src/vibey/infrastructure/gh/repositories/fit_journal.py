# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from vibey.infrastructure.gh.repositories.interfaces.fit_journal_interface import (
    FitJournalInterface,
)


class FitJournal(FitJournalInterface):
    """The fit journal on disk: one JSON object per line, appended and never rewritten.

    `FitLoop` writes its `observation` and `decision` entries through this, and the
    estimate's hardware series writes and reads its `hardware_sample` entries through it,
    so the file has one writer and one line format (sub-doctrine 10.e). `path=None` is a
    journal that keeps nothing, which is what `--no-journal` asks for.
    """

    def __init__(self, path: Path | None) -> None:
        self._path = path

    @property
    def path(self) -> Path | None:
        return self._path

    def append(self, entry: Mapping[str, object]) -> None:
        if self._path is None:
            return
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with self._path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(dict(entry), sort_keys=True) + "\n")
        except OSError:
            # A journal that cannot be written must never take the admission down with
            # it. Losing the record is bad; refusing the work because of it is worse.
            pass

    def entries(self, kind: str, *, last: int | None = None) -> list[dict[str, Any]]:
        """Every entry of `kind`, oldest first, or only the `last` of them. A missing,
        unreadable or partly corrupt journal yields what it can."""
        if self._path is None:
            return []
        try:
            lines = self._path.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError):
            return []
        found: list[dict[str, Any]] = []
        for line in lines:
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(entry, dict) and entry.get("kind") == kind:
                found.append(entry)
        if last is None:
            return found
        return found[-last:] if last > 0 else []
