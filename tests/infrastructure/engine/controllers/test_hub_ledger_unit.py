# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The hub's ledger listener and web audit over scripted results, with no server (#443)."""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest

from tests.fakes.orm import FakeDriver, FakeOrm, FakeResult
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.unknown_project import UnknownProject
from vibey.domain.engine.models.web_tool_unavailable import WebToolUnavailable
from vibey.infrastructure.engine.controllers.ledger_announcements import LedgerAnnouncements
from vibey.infrastructure.engine.controllers.postgres_web_audit import PostgresWebAudit

PROJECT = UUID("00000000-0000-4000-8000-000000000001")
NAMED = UUID("00000000-0000-4000-8000-000000000002")
AT = datetime(2026, 1, 1, tzinfo=UTC)


class _Listening(FakeDriver):
    closed = False

    async def close(self) -> None:
        self.closed = True


async def test_a_feed_is_woken_once_until_it_reads() -> None:
    conn = _Listening()

    async def connect() -> _Listening:
        return conn

    announcements = LedgerAnnouncements(connect)
    await announcements.stop()
    await announcements.start()
    heard = conn.listeners[LedgerAnnouncements.CHANNEL]

    with announcements.subscribe(PROJECT) as queue, announcements.subscribe(PROJECT) as other:
        for seq in (4, 5):
            heard(None, 1, "c", json.dumps({"project_id": str(PROJECT), "seq": seq}))  # type: ignore[operator]
        heard(None, 1, "c", "not an announcement")  # type: ignore[operator]
        heard(None, 1, "c", json.dumps({"project_id": str(NAMED), "seq": 9}))  # type: ignore[operator]
        assert queue.get_nowait() == 4 and other.get_nowait() == 4
        assert queue.empty()
    assert announcements._subscribers == {}

    await announcements.stop()

    assert conn.closed and conn.listeners == {}


def _project(project_id: UUID, phase: str = "build") -> dict[str, Any]:
    return {
        "id": project_id,
        "name": "p",
        "repo_path": str(Path("/repo")),
        "phase": phase,
        "cycle": 1,
        "max_cycles": 3,
        "config": {},
        "created_at": AT,
        "updated_at": AT,
    }


class _Appender:
    def __init__(self) -> None:
        self.drafts: list[Any] = []

    async def append(self, conn: object, draft: Any) -> None:
        self.drafts.append(draft)


def _audit(*rows: list[dict[str, Any]]) -> tuple[PostgresWebAudit, _Appender]:
    appender = _Appender()
    orm = FakeOrm(*(FakeResult(found) for found in rows))
    return PostgresWebAudit(orm, appender=appender), appender  # type: ignore[arg-type]


async def test_a_use_is_recorded_on_the_latest_and_the_named_project() -> None:
    audit, appender = _audit([_project(PROJECT)], [_project(NAMED)])

    written = await audit.record(EventKind.WEB_FETCHED, {"url": "u"}, AT, NAMED)

    assert written == 2
    assert [draft.project_id for draft in appender.drafts] == [PROJECT, NAMED]


async def test_naming_the_latest_project_records_it_once() -> None:
    audit, appender = _audit([_project(PROJECT)])

    assert await audit.record(EventKind.WEB_FETCHED, {}, AT, PROJECT) == 1


async def test_ready_needs_somewhere_to_record() -> None:
    audit, _ = _audit([_project(PROJECT)])
    await audit.ready(None)

    with pytest.raises(WebToolUnavailable, match="start a project"):
        await _audit([])[0].ready(None)
    with pytest.raises(UnknownProject):
        await _audit([_project(PROJECT)], [])[0].ready(NAMED)
    with pytest.raises(WebToolUnavailable, match="does not know"):
        await _audit([_project(PROJECT, "from-the-future")])[0].ready(None)
