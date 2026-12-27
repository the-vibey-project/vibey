# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import Any
from uuid import UUID

from sqlalchemy import ColumnElement, Select, Text, cast, literal, select
from sqlalchemy.sql.expression import FromClause

from vibey.domain.engine.models.actor import Actor
from vibey.domain.engine.models.actor_scope import ActorScope
from vibey.domain.engine.services.interfaces.ledger_query_interface import LedgerQueryInterface
from vibey.infrastructure.engine.repositories.interfaces.ledger_search_compiler_interface import (
    LedgerSearchCompilerInterface,
)
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables


class LedgerSearchCompiler(LedgerSearchCompilerInterface):
    """Turns a `LedgerQuery` into one `SELECT` over the `event` table (or the `events` a
    `TieredEventTable` hands it), every value bound.

    A `project_id` of None is every project the deployment holds. `seq` is not a global
    order, so that form orders by time, then project, then `seq`.
    """

    def __init__(self) -> None:
        self._events = OrmTables().table("event")

    def compile(
        self,
        project_id: UUID | None,
        query: LedgerQueryInterface,
        *,
        fetch: int,
        events: FromClause | None = None,
    ) -> Select[Any]:
        from vibey.infrastructure.engine.repositories.ledger_search_repository import (
            LedgerSearchRepository,
        )

        events = self._events if events is None else events
        where: list[ColumnElement[bool]] = []
        order: tuple[ColumnElement[Any], ...]
        if project_id is None:
            order = (
                events.c["produced_at"].desc(),
                events.c["project_id"].asc(),
                events.c["seq"].desc(),
            )
        else:
            order = (events.c["seq"].desc(),)
            where.append(events.c["project_id"] == project_id)
        if query.event_id is not None:
            where.append(events.c["event_id"] == query.event_id)
        if query.digest is not None:
            where.append(events.c["digest"] == query.digest)
        if query.actor is not None:
            where.append(self._actor(query.actor, events))
        if query.since is not None:
            where.append(events.c["produced_at"] >= query.since)
        if query.until is not None:
            where.append(events.c["produced_at"] < query.until)
        if query.kinds:
            where.append(events.c["kind"].in_(sorted(kind.value for kind in query.kinds)))
        if query.text is not None:
            where.append(
                cast(events.c["payload"], Text).ilike(
                    self.contains_pattern(query.text),
                    escape=LedgerSearchRepository.LIKE_ESCAPE,
                )
            )
        return select(events).where(*where).order_by(*order).limit(fetch)

    @staticmethod
    def contains_pattern(needle: str) -> str:
        """An `ILIKE` pattern matching `needle` anywhere, every character literal."""
        from vibey.infrastructure.engine.repositories.ledger_search_repository import (
            LedgerSearchRepository,
        )

        escaped = (
            needle.replace(
                LedgerSearchRepository.LIKE_ESCAPE, LedgerSearchRepository.LIKE_ESCAPE * 2
            )
            .replace("%", LedgerSearchRepository.LIKE_ESCAPE + "%")
            .replace("_", LedgerSearchRepository.LIKE_ESCAPE + "_")
        )
        return f"%{escaped}%"

    def _actor(self, actor: Actor, events: FromClause) -> ColumnElement[bool]:
        if actor.scope is ActorScope.SELF:
            return events.c["engine_id"].is_(None)
        if actor.scope is ActorScope.ENGINE:
            return events.c["engine_id"] == actor.name
        # Typed as the column's enum, so PostgreSQL compares provenance to provenance.
        return events.c["provenance"] == literal(actor.name, events.c["provenance"].type)
