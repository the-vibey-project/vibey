# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

from vibey.bootstrap.codexloop.services.interfaces.json_thread_catalog_interface import (
    JsonThreadCatalogInterface,
)
from vibey.domain.codexloop.models.thread_ref import ThreadRef


class _JsonThreadCatalog(JsonThreadCatalogInterface):
    def __init__(self, path: Path) -> None:
        self._path = path
        self._threads: dict[str, ThreadRef] = {}
        self._load()

    def _load(self) -> None:
        if not self._path.is_file():
            return
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return
        if not isinstance(raw, list):
            return
        for item in raw:
            if not isinstance(item, dict):
                continue
            try:
                ref = ThreadRef(
                    thread_id=str(item["thread_id"]),
                    cwd=str(item["cwd"]),
                    started_at=datetime.fromisoformat(str(item["started_at"])),
                    model=str(item["model"]),
                )
            except (KeyError, TypeError, ValueError):
                continue
            self._threads[ref.thread_id] = ref

    def _save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        payload = [
            {
                "thread_id": ref.thread_id,
                "cwd": ref.cwd,
                "started_at": ref.started_at.isoformat(),
                "model": ref.model,
            }
            for ref in self._threads.values()
        ]
        self._path.write_text(json.dumps(payload) + "\n", encoding="utf-8")

    def list_threads(self) -> Sequence[ThreadRef]:
        return list(self._threads.values())

    def get(self, thread_id: str) -> ThreadRef | None:
        return self._threads.get(thread_id)

    def record(self, ref: ThreadRef) -> None:
        self._threads[ref.thread_id] = ref
        self._save()
