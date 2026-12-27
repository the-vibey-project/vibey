# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`LedgerSearch` over real Postgres: every criterion in SQL, every value bound."""

import json
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import asyncpg
import pytest
from sqlalchemy import Select
from sqlalchemy.dialects.postgresql.asyncpg import dialect

from vibey.application.engine.services.interfaces.ledger_search_interface import (
    LedgerSearchInterface,
)
from vibey.domain.engine.models.actor import Actor
from vibey.domain.engine.models.actor_scope import ActorScope
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.unrecognized_event_kind import UnrecognizedEventKind
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.ledger_query import LedgerQuery
from vibey.infrastructure.engine.models.event_row_mapper import (
    EventRowMapper,
)
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.ledger_repository import LedgerRepository
from vibey.infrastructure.engine.repositories.ledger_search_compiler import LedgerSearchCompiler
from vibey.infrastructure.engine.repositories.ledger_search_repository import LedgerSearchRepository
from vibey.infrastructure.engine.repositories.postgres_ledger_repository import (
    PostgresLedgerRepository,
)
from vibey.infrastructure.engine.repositories.postgres_ledger_search_repository import (
    PostgresLedgerSearchRepository,
)
from vibey.infrastructure.engine.services.interfaces.ledger_search_compiler_interface import (
    LedgerSearchCompilerInterface,
)

T0 = datetime(2026, 9, 18, 12, 0, tzinfo=UTC)


def _draft(
    project_id: UUID,
    *,
    at: int,
    kind: EventKind = EventKind.TURN_COMPLETED,
    engine_id: EngineId | None = EngineId.CLAUDELOOP,
    provenance: Provenance = Provenance.AGENT,
    payload: Mapping[str, object] | None = None,
) -> LedgerEventDraft:
    body = dict(payload) if payload is not None else {"minute": at}
    return LedgerEventDraft(
        project_id=project_id,
        cycle=1,
        phase=Phase.BUILD,
        kind=kind,
        engine_id=engine_id,
        job_id=None,
        causation_id=None,
        correlation_id=project_id,
        provenance=provenance,
        produced_at=T0 + timedelta(minutes=at),
        payload=body,
        digest=Ledger.digest_event(body),
    )


async def _seed(pool: asyncpg.Pool, project_id: UUID) -> list[LedgerEvent]:
    """Six events, one per minute from T0, each distinguishable on one axis."""
    ledger = PostgresLedgerRepository(pool)
    drafts = [
        _draft(project_id, at=0, kind=EventKind.QUESTION_ASKED, engine_id=None,
               provenance=Provenance.TRUSTED, payload={"text": "What is the GOAL?"}),
        _draft(project_id, at=1, kind=EventKind.ANSWER_GIVEN, engine_id=None,
               provenance=Provenance.TRUSTED, payload={}),
        _draft(project_id, at=2, engine_id=EngineId.CODEXLOOP, payload={"note": "100% done"}),
        _draft(project_id, at=3, payload={"note": "1000 done"}),
        _draft(project_id, at=4, kind=EventKind.FINDING_RAISED, provenance=Provenance.UNTRUSTED,
               payload={}),
        _draft(project_id, at=5, kind=EventKind.FINDING_RESOLVED, payload={"path": "a_b\\c"}),
    ]  # fmt: skip
    return [await ledger.append(draft) for draft in drafts]


async def _seqs(pool: asyncpg.Pool, project_id: UUID, query: LedgerQuery) -> list[int]:
    result = await PostgresLedgerSearchRepository(pool).search(project_id, query)
    return [event.seq for event in result.events]


# -- the compiler, without a database --------------------------------------


def _compiled(statement: Select[Any]) -> tuple[str, tuple[object, ...]]:
    """The statement as asyncpg would receive it: its SQL on one line, and its values."""
    built = statement.compile(dialect=dialect(), compile_kwargs={"render_postcompile": True})
    text = " ".join(str(built).split())
    return text[text.index(" FROM event") :], tuple(
        built.params[n] for n in built.positiontup or ()
    )


def test_no_criteria_is_the_project_newest_first() -> None:
    project_id = uuid4()
    text, values = _compiled(LedgerSearchCompiler().compile(project_id, LedgerQuery(), fetch=51))
    assert (
        text
        == " FROM event WHERE event.project_id = $1::UUID ORDER BY event.seq DESC LIMIT $2::INTEGER"
    )
    assert values == (project_id, 51)


def test_a_deployment_wide_search_names_no_project_and_orders_by_time() -> None:
    text, values = _compiled(LedgerSearchCompiler().compile(None, LedgerQuery(), fetch=51))
    assert "WHERE" not in text
    assert "ORDER BY event.produced_at DESC, event.project_id ASC, event.seq DESC" in text
    assert values == (51,)


def test_a_deployment_wide_search_keeps_every_criterion() -> None:
    query = LedgerQuery(digest="d" * 64)
    text, values = _compiled(LedgerSearchCompiler().compile(None, query, fetch=2))
    assert "WHERE event.digest = $1::VARCHAR ORDER BY event.produced_at" in text
    assert values == ("d" * 64, 2)


def test_every_criterion_is_a_placeholder_and_every_value_an_argument() -> None:
    project_id, event_id = uuid4(), uuid4()
    digest = Ledger.digest_event({})
    query = LedgerQuery(
        event_id=event_id,
        digest=digest,
        actor=Actor(ActorScope.ENGINE, "codexloop"),
        since=T0,
        until=T0 + timedelta(hours=1),
        kinds=frozenset({EventKind.FINDING_RESOLVED, EventKind.FINDING_RAISED}),
        text="50%",
        limit=3,
    )
    text, values = _compiled(LedgerSearchCompiler().compile(project_id, query, fetch=4))

    for clause in (
        "event.project_id = ",
        "event.event_id = ",
        "event.digest = ",
        "event.engine_id = ",
        "event.produced_at >= ",
        "event.produced_at < ",
        "event.kind IN ",
        "CAST(event.payload AS TEXT) ILIKE ",
        "ESCAPE ",
        "ORDER BY event.seq DESC LIMIT ",
    ):
        assert clause in text, clause
    # Every value is bound, and none is in the text.
    assert len(values) == 10
    assert set(values) == {
        project_id,
        event_id,
        digest,
        "codexloop",
        T0,
        T0 + timedelta(hours=1),
        "FindingRaised",
        "FindingResolved",
        "%50\\%%",
        4,
    }
    assert "codexloop" not in text and "50" not in text.replace(digest, "")


_ACTOR_CLAUSES = {
    ActorScope.ENGINE: ("event.engine_id = $2::VARCHAR", ("x",)),
    ActorScope.PROVENANCE: ("event.provenance = $2::provenance", ("x",)),
    ActorScope.SELF: ("event.engine_id IS NULL", ()),
}


@pytest.mark.parametrize("scope", list(ActorScope))
def test_every_actor_scope_has_its_own_clause(scope: ActorScope) -> None:
    """A scope added to the domain without a clause here fails with KeyError --
    the compiler would otherwise read it as a provenance."""
    clause, bound = _ACTOR_CLAUSES[scope]
    project_id = uuid4()
    query = LedgerQuery(actor=Actor(scope, "x"))
    text, values = _compiled(LedgerSearchCompiler().compile(project_id, query, fetch=2))
    assert f"AND {clause} ORDER BY" in text
    assert values == (project_id, *bound, 2)


@pytest.mark.parametrize(
    ("needle", "pattern"),
    [
        ("plain", "%plain%"),
        ("50%", "%50\\%%"),
        ("a_b", "%a\\_b%"),
        ("back\\slash", "%back\\\\slash%"),
    ],
)
def test_the_needle_is_matched_literally(needle: str, pattern: str) -> None:
    assert LedgerSearchCompiler.contains_pattern(needle) == pattern


def test_nothing_a_searcher_types_reaches_the_sql_text() -> None:
    hostile = "'; DROP TABLE event; --"
    query = LedgerQuery(text=hostile)
    text, values = _compiled(LedgerSearchCompiler().compile(uuid4(), query, fetch=2))
    assert hostile not in text
    assert "DROP" not in text
    assert f"%{hostile}%" in values


def test_the_seams_are_satisfied() -> None:
    statement = LedgerSearchRepository.ledger_search_sql().compile(uuid4(), LedgerQuery(), fetch=1)
    assert isinstance(LedgerSearchRepository.ledger_search_sql(), LedgerSearchCompilerInterface)
    assert isinstance(statement, Select)
    assert isinstance(LedgerRepository.event_rows(), EventRowMapper)


# -- against Postgres -------------------------------------------------------


async def test_the_repository_is_the_application_port(orm: PostgresOrmInterface) -> None:
    assert isinstance(PostgresLedgerSearchRepository(orm), LedgerSearchInterface)


async def test_no_criteria_returns_the_latest_events_oldest_first(
    orm: PostgresOrmInterface, orm_project_id: UUID
) -> None:
    events = await _seed(orm, orm_project_id)
    result = await PostgresLedgerSearchRepository(orm).search(orm_project_id, LedgerQuery())

    assert result.events == tuple(events)
    assert result.truncated is False


async def test_the_limit_keeps_the_latest_and_says_older_ones_were_cut(
    orm: PostgresOrmInterface, orm_project_id: UUID
) -> None:
    await _seed(orm, orm_project_id)
    repo = PostgresLedgerSearchRepository(orm)

    cut = await repo.search(orm_project_id, LedgerQuery(limit=2))
    exact = await repo.search(orm_project_id, LedgerQuery(limit=6))

    assert [e.seq for e in cut.events] == [5, 6]
    assert cut.truncated is True
    assert len(exact.events) == 6
    assert exact.truncated is False


async def test_by_record_id(orm: PostgresOrmInterface, orm_project_id: UUID) -> None:
    events = await _seed(orm, orm_project_id)
    assert await _seqs(orm, orm_project_id, LedgerQuery(event_id=events[3].event_id)) == [4]
    assert await _seqs(orm, orm_project_id, LedgerQuery(event_id=uuid4())) == []


async def test_a_digest_matches_every_record_with_that_payload(
    orm: PostgresOrmInterface, orm_project_id: UUID
) -> None:
    await _seed(orm, orm_project_id)
    empty = LedgerQuery(digest=Ledger.digest_event({}))
    assert await _seqs(orm, orm_project_id, empty) == [2, 5]


@pytest.mark.parametrize(
    ("actor", "seqs"),
    [
        (Actor(ActorScope.ENGINE, "claudeloop"), [4, 5, 6]),
        (Actor(ActorScope.ENGINE, "codexloop"), [3]),
        (Actor(ActorScope.SELF, LedgerQuery.SELF_ACTOR), [1, 2]),
        (Actor(ActorScope.PROVENANCE, "trusted"), [1, 2]),
        (Actor(ActorScope.PROVENANCE, "untrusted"), [5]),
    ],
)
async def test_by_actor(
    orm: PostgresOrmInterface, orm_project_id: UUID, actor: Actor, seqs: list[int]
) -> None:
    await _seed(orm, orm_project_id)
    assert await _seqs(orm, orm_project_id, LedgerQuery(actor=actor)) == seqs


async def test_the_time_window_is_half_open(
    orm: PostgresOrmInterface, orm_project_id: UUID
) -> None:
    await _seed(orm, orm_project_id)
    window = LedgerQuery(since=T0 + timedelta(minutes=1), until=T0 + timedelta(minutes=3))
    assert await _seqs(orm, orm_project_id, window) == [2, 3]
    assert await _seqs(orm, orm_project_id, LedgerQuery(since=T0 + timedelta(minutes=5))) == [6]
    assert await _seqs(orm, orm_project_id, LedgerQuery(until=T0 + timedelta(minutes=1))) == [1]


async def test_any_of_several_kinds(orm: PostgresOrmInterface, orm_project_id: UUID) -> None:
    await _seed(orm, orm_project_id)
    findings = LedgerQuery(kinds=frozenset({EventKind.FINDING_RAISED, EventKind.FINDING_RESOLVED}))
    assert await _seqs(orm, orm_project_id, findings) == [5, 6]


def test_an_unrecognized_kind_is_bound_as_its_exact_text() -> None:
    """vibey#275: a kind this vibey does not know is searched for as stored."""
    query = LedgerQuery(
        kinds=frozenset({EventKind.FINDING_RAISED, UnrecognizedEventKind("FutureKindX")})
    )
    text, values = _compiled(LedgerSearchCompiler().compile(uuid4(), query, fetch=2))
    assert "event.kind IN " in text
    assert {"FindingRaised", "FutureKindX"} <= set(values)


async def test_a_kind_a_newer_vibey_wrote_is_found_and_read_back(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    await _seed(migrated_pool, project_id)
    payload = {"transcript_ref": "runs/1/t.jsonl"}
    async with migrated_pool.acquire() as conn:
        # A newer vibey's appender, through the same SQL function.
        await conn.execute(
            "SELECT append_event($1, 1, 'build', 'FutureKindX', NULL, NULL, NULL, $1, "
            "'agent', $2, $3::jsonb, $4)",
            project_id,
            T0 + timedelta(minutes=6),
            json.dumps(payload),
            Ledger.digest_event(payload),
        )

    everything = await PostgresLedgerSearchRepository(migrated_pool).search(
        project_id, LedgerQuery()
    )
    assert [event.seq for event in everything.events] == [1, 2, 3, 4, 5, 6, 7]
    assert everything.events[-1].kind == UnrecognizedEventKind("FutureKindX")

    by_kind = LedgerQuery(kinds=frozenset({UnrecognizedEventKind("FutureKindX")}))
    assert await _seqs(migrated_pool, project_id, by_kind) == [7]
    # Exact: a case variant is another kind, and finds nothing.
    other_case = LedgerQuery(kinds=frozenset({UnrecognizedEventKind("futurekindx")}))
    assert await _seqs(migrated_pool, project_id, other_case) == []


async def test_text_is_case_insensitive(orm: PostgresOrmInterface, orm_project_id: UUID) -> None:
    await _seed(orm, orm_project_id)
    assert await _seqs(orm, orm_project_id, LedgerQuery(text="goal")) == [1]
    assert await _seqs(orm, orm_project_id, LedgerQuery(text="nowhere")) == []


async def test_wildcards_in_the_text_are_literal(
    orm: PostgresOrmInterface, orm_project_id: UUID
) -> None:
    await _seed(orm, orm_project_id)
    # Unescaped, "100%" would also match "1000 done", and "a_b" any "a?b".
    assert await _seqs(orm, orm_project_id, LedgerQuery(text="100%")) == [3]
    assert await _seqs(orm, orm_project_id, LedgerQuery(text="a_b")) == [6]


async def test_a_hostile_needle_is_just_text(
    orm: PostgresOrmInterface, orm_project_id: UUID
) -> None:
    await _seed(orm, orm_project_id)
    hostile = LedgerQuery(text="'); DELETE FROM project; --")
    assert await _seqs(orm, orm_project_id, hostile) == []
    assert len(await _seqs(orm, orm_project_id, LedgerQuery())) == 6


async def test_criteria_combine_with_and(orm: PostgresOrmInterface, orm_project_id: UUID) -> None:
    await _seed(orm, orm_project_id)
    query = LedgerQuery(actor=Actor(ActorScope.ENGINE, "claudeloop"), text="done")
    assert await _seqs(orm, orm_project_id, query) == [4]


async def test_a_search_never_crosses_into_another_project(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    await _seed(migrated_pool, project_id)
    async with migrated_pool.acquire() as conn:
        other = await conn.fetchval(
            "INSERT INTO project (name, repo_path, config) "
            "VALUES ('other', '/tmp/other', '{}'::jsonb) RETURNING id"
        )
    other_id = UUID(str(other))
    await _seed(migrated_pool, other_id)

    everything = await PostgresLedgerSearchRepository(migrated_pool).search(
        project_id, LedgerQuery(digest=Ledger.digest_event({}))
    )
    assert {e.project_id for e in everything.events} == {project_id}


async def test_the_search_indexes_exist(migrated_pool: asyncpg.Pool) -> None:
    async with migrated_pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT indexname, indexdef FROM pg_indexes WHERE tablename = 'event'"
        )
    definitions = {row["indexname"]: row["indexdef"] for row in rows}
    assert "(digest)" in definitions["event_digest"]
    assert "(project_id, produced_at)" in definitions["event_project_produced_at"]
    assert "(project_id, engine_id, seq)" in definitions["event_project_engine"]


async def test_a_substituted_compiler_and_row_mapper_are_used(
    orm: PostgresOrmInterface, orm_project_id: UUID
) -> None:
    seeded = await _seed(orm, orm_project_id)
    seen: list[str] = []

    class _Rows:
        def to_event(self, row: Mapping[str, Any]) -> LedgerEvent:
            seen.append(str(row["event_id"]))
            return LedgerRepository.event_rows().to_event(row)

    class _OnlyTheFirst:
        def compile(
            self, orm_project_id: UUID, query: LedgerQuery, *, fetch: int, events: Any = None
        ) -> Select[Any]:
            return LedgerSearchCompiler().compile(
                orm_project_id, LedgerQuery(event_id=seeded[0].event_id), fetch=fetch, events=events
            )

    repo = PostgresLedgerSearchRepository(orm, compiler=_OnlyTheFirst(), rows=_Rows())
    result = await repo.search(orm_project_id, LedgerQuery())

    assert [e.seq for e in result.events] == [1]
    assert seen == [str(seeded[0].event_id)]
