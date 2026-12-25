# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The hub's stores in memory: paired devices, ACP sessions and web-tool audit."""

import json
from collections.abc import Mapping
from datetime import datetime
from typing import Any
from uuid import UUID

from tests.fakes.project_events import ProjectEvents
from tests.fakes.system import FakeClock
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.contracts.session_event import SessionEvent
from vibey.application.engine.contracts.session_record import SessionRecord
from vibey.application.engine.contracts.session_summary import SessionSummary
from vibey.domain.engine.models.acp_session_limit_reached import AcpSessionLimitReached
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.session_event_conflict import SessionEventConflict
from vibey.domain.engine.models.web_tool_unavailable import WebToolUnavailable
from vibey.infrastructure.engine.controllers.postgres_web_audit import PostgresWebAudit


class InMemoryPairingLedger:
    """Implements `PairingLedgerInterface`: one event under every project."""

    def __init__(self, events: ProjectEvents) -> None:
        self._events = events

    async def record(self, kind: EventKind, payload: Mapping[str, object], at: datetime) -> int:
        projects = await self._events.projects.list_all()
        for project in projects:
            await self._events.append(project, kind, payload, at)
        return len(projects)


class InMemoryWebAudit:
    """Implements `WebAuditPortInterface`: the newest project's ledger, and the named one's."""

    def __init__(self, events: ProjectEvents) -> None:
        self._events = events

    async def ready(self, project_id: UUID | None) -> None:
        await self._targets(project_id)

    async def record(
        self,
        kind: EventKind,
        payload: Mapping[str, object],
        at: datetime,
        project_id: UUID | None,
    ) -> int:
        projects = await self._targets(project_id)
        for project in projects:
            await self._events.append(project, kind, payload, at)
        return len(projects)

    async def _targets(self, project_id: UUID | None) -> list[ProjectRecord]:
        latest = await self._events.projects.get_latest()
        if latest is None:
            raise WebToolUnavailable(PostgresWebAudit.NO_LEDGER)
        if project_id is None or project_id == latest.project_id:
            return [latest]
        return [latest, await self._events.require(project_id)]


class InMemoryAcpSessionRepository:
    """Implements `AcpSessionRepositoryInterface`."""

    def __init__(self) -> None:
        self._clock = FakeClock()
        self._sessions: dict[str, tuple[str, str, datetime]] = {}
        self._events: dict[str, dict[int, tuple[SessionEvent, datetime]]] = {}

    async def create(self, session_id: str, cwd: str, created_by: str, *, limit: int) -> bool:
        owned = sum(1 for _, owner, _ in self._sessions.values() if owner == created_by)
        if owned >= limit or session_id in self._sessions:
            return False
        self._sessions[session_id] = (cwd, created_by, self._clock.now())
        return True

    async def append(
        self, session_id: str, seq: int, kind: str, payload: Mapping[str, Any], *, limit: int
    ) -> bool:
        document = json.loads(json.dumps(dict(payload)))
        events = self._events.setdefault(session_id, {})
        held = events.get(seq)
        if held is None:
            if seq > limit:
                raise AcpSessionLimitReached(
                    f"session {session_id} holds the most events the hub keeps ({limit})"
                )
            events[seq] = (SessionEvent(seq=seq, kind=kind, payload=document), self._clock.now())
        elif (held[0].kind, held[0].payload) != (kind, document):
            raise SessionEventConflict(
                f"session {session_id} already holds another event at seq {seq}"
            )
        return True

    async def events_after(
        self, session_id: str, after: int, limit: int
    ) -> tuple[SessionEvent, ...]:
        return tuple(e for e in self._in_order(session_id) if e.seq > after)[:limit]

    async def list(
        self,
        created_by: str,
        *,
        cwd: str | None,
        cursor: tuple[datetime, str] | None,
        limit: int,
    ) -> tuple[SessionRecord, ...]:
        records = []
        for session_id, (where, owner, created) in self._sessions.items():
            if owner != created_by or (cwd is not None and where != cwd):
                continue
            events = self._in_order(session_id)
            newest = self._events[session_id][events[-1].seq][1] if events else created
            title = self._newest(session_id, "title")
            records.append(
                SessionRecord(
                    session_id=session_id,
                    cwd=where,
                    title=None if title is None else title.get("title"),
                    updated_at=newest,
                    closed=bool(events) and events[-1].kind == "closed",
                )
            )
        records.sort(key=lambda r: (r.updated_at, r.session_id), reverse=True)
        if cursor is not None:
            records = [r for r in records if (r.updated_at, r.session_id) < cursor]
        return tuple(records[:limit])

    async def owner(self, session_id: str) -> tuple[str, str] | None:
        held = self._sessions.get(session_id)
        return None if held is None else (held[1], held[0])

    async def summary(self, session_id: str) -> SessionSummary:
        events = self._in_order(session_id)
        return SessionSummary(
            newest_seq=events[-1].seq if events else 0,
            mode=self._newest(session_id, "mode"),
            attach=self._newest(session_id, "attach"),
            title=self._newest(session_id, "title"),
        )

    def _in_order(self, session_id: str) -> tuple[SessionEvent, ...]:
        return tuple(e for _, (e, _) in sorted(self._events.get(session_id, {}).items()))

    def _newest(self, session_id: str, kind: str) -> dict[str, Any] | None:
        found = [e for e in self._in_order(session_id) if e.kind == kind]
        return dict(found[-1].payload) if found else None
