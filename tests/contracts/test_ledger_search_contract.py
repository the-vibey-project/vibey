# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Contract: InMemoryLedgerSearch answers as PostgresLedgerSearchRepository does."""

from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
import pytest_asyncio

from tests.contracts.conftest import NewProject
from tests.fakes.ledger_publication import InMemoryLedgerSearch
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.infrastructure.db.migrated_database import MigratedDatabase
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
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.postgres_ledger_repository import (
    PostgresLedgerRepository,
)
from vibey.infrastructure.engine.repositories.postgres_ledger_search_repository import (
    PostgresLedgerSearchRepository,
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


async def _seed(ledger: object, project_id: UUID) -> list[LedgerEvent]:
    """Six events, one per minute from T0, each distinguishable on one axis."""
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


async def _seqs(book: "Book", project_id: UUID, query: LedgerQuery) -> list[int]:
    result = await book.search.search(project_id, query)
    return [event.seq for event in result.events]


class Book:
    """A ledger and the search over it, sharing one store."""

    def __init__(self, ledger: object, search: object) -> None:
        self.ledger = ledger
        self.search = search


@pytest.fixture
def book(database: MigratedDatabase | None) -> Book:
    if database is None:
        ledger = InMemoryLedgerRepository(None)
        return Book(ledger, InMemoryLedgerSearch(ledger))
    return Book(PostgresLedgerRepository(database), PostgresLedgerSearchRepository(database))


@pytest_asyncio.fixture
async def project_id(new_project: NewProject) -> UUID:
    return await new_project()


async def test_no_criteria_returns_the_latest_events_oldest_first(
    book: Book, project_id: UUID
) -> None:
    events = await _seed(book.ledger, project_id)
    result = await book.search.search(project_id, LedgerQuery())

    assert result.events == tuple(events)
    assert result.truncated is False


async def test_the_limit_keeps_the_latest_and_says_older_ones_were_cut(
    book: Book, project_id: UUID
) -> None:
    await _seed(book.ledger, project_id)
    repo = book.search

    cut = await repo.search(project_id, LedgerQuery(limit=2))
    exact = await repo.search(project_id, LedgerQuery(limit=6))

    assert [e.seq for e in cut.events] == [5, 6]
    assert cut.truncated is True
    assert len(exact.events) == 6
    assert exact.truncated is False


async def test_by_record_id(book: Book, project_id: UUID) -> None:
    events = await _seed(book.ledger, project_id)
    assert await _seqs(book, project_id, LedgerQuery(event_id=events[3].event_id)) == [4]
    assert await _seqs(book, project_id, LedgerQuery(event_id=uuid4())) == []


async def test_a_digest_matches_every_record_with_that_payload(
    book: Book, project_id: UUID
) -> None:
    await _seed(book.ledger, project_id)
    empty = LedgerQuery(digest=Ledger.digest_event({}))
    assert await _seqs(book, project_id, empty) == [2, 5]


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
async def test_by_actor(book: Book, project_id: UUID, actor: Actor, seqs: list[int]) -> None:
    await _seed(book.ledger, project_id)
    assert await _seqs(book, project_id, LedgerQuery(actor=actor)) == seqs


async def test_the_time_window_is_half_open(book: Book, project_id: UUID) -> None:
    await _seed(book.ledger, project_id)
    window = LedgerQuery(since=T0 + timedelta(minutes=1), until=T0 + timedelta(minutes=3))
    assert await _seqs(book, project_id, window) == [2, 3]
    assert await _seqs(book, project_id, LedgerQuery(since=T0 + timedelta(minutes=5))) == [6]
    assert await _seqs(book, project_id, LedgerQuery(until=T0 + timedelta(minutes=1))) == [1]


async def test_any_of_several_kinds(book: Book, project_id: UUID) -> None:
    await _seed(book.ledger, project_id)
    findings = LedgerQuery(kinds=frozenset({EventKind.FINDING_RAISED, EventKind.FINDING_RESOLVED}))
    assert await _seqs(book, project_id, findings) == [5, 6]


async def test_a_kind_a_newer_vibey_wrote_is_found_and_read_back(
    book: Book, project_id: UUID
) -> None:
    await _seed(book.ledger, project_id)
    payload = {"transcript_ref": "runs/1/t.jsonl"}
    newer = _draft(project_id, at=6, kind=UnrecognizedEventKind("FutureKindX"), payload=payload)
    await book.ledger.append(newer)

    everything = await book.search.search(project_id, LedgerQuery())
    assert [event.seq for event in everything.events] == [1, 2, 3, 4, 5, 6, 7]
    assert everything.events[-1].kind == UnrecognizedEventKind("FutureKindX")

    by_kind = LedgerQuery(kinds=frozenset({UnrecognizedEventKind("FutureKindX")}))
    assert await _seqs(book, project_id, by_kind) == [7]
    # Exact: a case variant is another kind, and finds nothing.
    other_case = LedgerQuery(kinds=frozenset({UnrecognizedEventKind("futurekindx")}))
    assert await _seqs(book, project_id, other_case) == []


async def test_text_is_case_insensitive(book: Book, project_id: UUID) -> None:
    await _seed(book.ledger, project_id)
    assert await _seqs(book, project_id, LedgerQuery(text="goal")) == [1]
    assert await _seqs(book, project_id, LedgerQuery(text="nowhere")) == []


async def test_wildcards_in_the_text_are_literal(book: Book, project_id: UUID) -> None:
    await _seed(book.ledger, project_id)
    # Unescaped, "100%" would also match "1000 done", and "a_b" any "a?b".
    assert await _seqs(book, project_id, LedgerQuery(text="100%")) == [3]
    assert await _seqs(book, project_id, LedgerQuery(text="a_b")) == [6]


async def test_a_hostile_needle_is_just_text(book: Book, project_id: UUID) -> None:
    await _seed(book.ledger, project_id)
    hostile = LedgerQuery(text="'); DELETE FROM project; --")
    assert await _seqs(book, project_id, hostile) == []
    assert len(await _seqs(book, project_id, LedgerQuery())) == 6


async def test_criteria_combine_with_and(book: Book, project_id: UUID) -> None:
    await _seed(book.ledger, project_id)
    query = LedgerQuery(actor=Actor(ActorScope.ENGINE, "claudeloop"), text="done")
    assert await _seqs(book, project_id, query) == [4]


async def test_a_search_never_crosses_into_another_project(
    book: Book, project_id: UUID, new_project: NewProject
) -> None:
    await _seed(book.ledger, project_id)
    other_id = await new_project()
    await _seed(book.ledger, other_id)

    everything = await book.search.search(project_id, LedgerQuery(digest=Ledger.digest_event({})))
    assert {e.project_id for e in everything.events} == {project_id}


def _payload_draft(project_id: UUID, at: int, payload: Mapping[str, object]) -> LedgerEventDraft:
    return _draft(project_id, at=at, payload=payload)


async def test_text_match_is_case_insensitive_and_literal(book: Book, project_id: UUID) -> None:
    await book.ledger.append(_payload_draft(project_id, 0, {"note": "Fifty% of A_B"}))
    await book.ledger.append(_payload_draft(project_id, 1, {"note": "Fifty of AxB"}))

    assert await _seqs(book, project_id, LedgerQuery(text="FIFTY%")) == [1]
    assert await _seqs(book, project_id, LedgerQuery(text="a_b")) == [1]


async def test_limit_keeps_the_newest_and_reports_truncation(book: Book, project_id: UUID) -> None:
    await _seed(book.ledger, project_id)

    result = await book.search.search(project_id, LedgerQuery(limit=3))

    assert [event.seq for event in result.events] == [4, 5, 6]
    assert result.truncated is True


async def _seed_two_projects(
    book: Book, new_project: NewProject
) -> tuple[UUID, UUID, list[LedgerEvent]]:
    """Two projects, one instant shared by both, sorted so the first id is the lower."""
    first, second = sorted([await new_project(), await new_project()])
    drafts = [
        _draft(first, at=0, payload={"note": "oldest"}),
        _draft(second, at=1, kind=EventKind.FINDING_RAISED, engine_id=EngineId.CODEXLOOP,
               provenance=Provenance.UNTRUSTED, payload={"note": "needle"}),
        _draft(first, at=2, payload={"note": "tie"}),
        _draft(second, at=2, payload={"note": "tie"}),
        _draft(second, at=3, payload={"note": "newest"}),
    ]  # fmt: skip
    return first, second, [await book.ledger.append(draft) for draft in drafts]  # type: ignore[attr-defined]


def _ids(events: tuple[LedgerEvent, ...]) -> list[tuple[UUID, int]]:
    return [(event.project_id, event.seq) for event in events]


async def test_search_all_returns_the_newest_matches_across_projects_oldest_first(
    book: Book, new_project: NewProject
) -> None:
    first, second, events = await _seed_two_projects(book, new_project)

    result = await book.search.search_all(LedgerQuery())  # type: ignore[attr-defined]

    # Newest first is time, then project ascending: at the shared instant the lower
    # project id ranks newer, so oldest first it comes after the higher one.
    assert _ids(result.events) == [(first, 1), (second, 1), (second, 2), (first, 2), (second, 3)]
    assert result.truncated is False
    assert sorted(result.events, key=lambda e: e.event_id) == sorted(
        events, key=lambda e: e.event_id
    )


async def test_search_all_reports_that_older_matches_were_left_out(
    book: Book, new_project: NewProject
) -> None:
    first, second, _ = await _seed_two_projects(book, new_project)

    cut = await book.search.search_all(LedgerQuery(limit=2))  # type: ignore[attr-defined]
    exact = await book.search.search_all(LedgerQuery(limit=5))  # type: ignore[attr-defined]

    assert _ids(cut.events) == [(first, 2), (second, 3)]
    assert cut.truncated is True
    assert exact.truncated is False


async def test_search_all_applies_every_criterion(book: Book, new_project: NewProject) -> None:
    first, second, events = await _seed_two_projects(book, new_project)
    needle = events[1]
    queries = [
        LedgerQuery(event_id=needle.event_id),
        LedgerQuery(digest=needle.digest),
        LedgerQuery(actor=Actor(ActorScope.ENGINE, "codexloop")),
        LedgerQuery(actor=Actor(ActorScope.PROVENANCE, "untrusted")),
        LedgerQuery(kinds=frozenset({EventKind.FINDING_RAISED})),
        LedgerQuery(text="NEEDLE"),
        LedgerQuery(since=T0 + timedelta(minutes=1), until=T0 + timedelta(minutes=2)),
    ]
    for query in queries:
        result = await book.search.search_all(query)  # type: ignore[attr-defined]
        assert _ids(result.events) == [(second, needle.seq)], query
    self_only = LedgerQuery(actor=Actor(ActorScope.SELF, LedgerQuery.SELF_ACTOR))
    assert (await book.search.search_all(self_only)).events == ()  # type: ignore[attr-defined]


async def test_search_all_of_an_empty_deployment_matches_nothing(book: Book) -> None:
    result = await book.search.search_all(LedgerQuery())  # type: ignore[attr-defined]

    assert result.events == ()
    assert result.truncated is False
