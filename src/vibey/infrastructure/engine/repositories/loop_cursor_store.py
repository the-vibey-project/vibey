# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A loop's round-robin cursors in its state directory (ADR-0046 §2); database-free.

The file is replaced atomically. An unreadable file restarts the round robin: it never
crashes the router.
"""

from __future__ import annotations

import json
import os
from collections.abc import Sequence
from pathlib import Path
from uuid import UUID, uuid4

import structlog

from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
from vibey.domain.engine.models.seat_cursor import SeatCursor
from vibey.infrastructure.engine.repositories.interfaces.loop_cursor_store_interface import (
    LoopCursorStoreInterface,
)


class LoopCursorStore(LoopCursorStoreInterface):
    """Cursors under `<root>/cursors/<project_id>.json`; `_.json` for no project."""

    def __init__(self, root: Path, *, logger: LoggerInterface | None = None) -> None:
        self._root = root
        self._log: LoggerInterface = (
            logger if logger is not None else structlog.get_logger(__name__)
        )

    def load(self, project_id: UUID | None) -> tuple[SeatCursor, ...]:
        path = self._cursor_path(project_id)
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(raw, list):
                raise ValueError("cursors are not a list")
            return tuple(self._cursor(item) for item in raw)
        except FileNotFoundError:
            return ()
        except (OSError, ValueError, KeyError, TypeError):
            self._log.warning("loop_cursors_unreadable", path=str(path))
            return ()

    def save(self, project_id: UUID | None, cursors: Sequence[SeatCursor]) -> None:
        path = self._cursor_path(project_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_name(f"{path.name}.{uuid4().hex}.tmp")
        rows = [{"engine_id": c.engine_id, "current": c.current, "order": c.order} for c in cursors]
        try:
            temp.write_text(json.dumps(rows, sort_keys=True), encoding="utf-8")
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)

    @staticmethod
    def _cursor(item: object) -> SeatCursor:
        if not isinstance(item, dict):
            raise TypeError("a cursor is not an object")
        engine_id, current, order = item["engine_id"], item["current"], item["order"]
        if not isinstance(engine_id, str) or type(current) is not int or type(order) is not int:
            raise TypeError("a cursor field has the wrong type")
        return SeatCursor(engine_id=engine_id, current=current, order=order)

    def _cursor_path(self, project_id: UUID | None) -> Path:
        return self._root / "cursors" / f"{project_id if project_id is not None else '_'}.json"
