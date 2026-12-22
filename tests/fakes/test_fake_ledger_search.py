# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The in-memory `LedgerSearch` answers as the PostgreSQL one does.

The cases, drafts and expected values are those of
`tests/infrastructure/db/test_ledger_search_repository.py`.
"""

from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest

from tests.fakes.ledger_publication import InMemoryLedgerSearch
from tests.fakes.ledger_repository import InMemoryLedgerRepository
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
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft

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


async def _seed(ledger: InMemoryLedgerRepository, project_id: UUID) -> list[LedgerEvent]:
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


async def _seqs(
    ledger: InMemoryLedgerRepository, project_id: UUID, query: LedgerQuery
) -> list[int]:
    result = await InMemoryLedgerSearch(ledger).search(project_id, query)
    return [event.seq for event in result.events]


@pytest.fixture
def ledger() -> InMemoryLedgerRepository:
    # None: the fake keeps no project table, so any project id is accepted.
    return InMemoryLedgerRepository(None)


@pytest.fixture
def project_id() -> UUID:
    return uuid4()


async def test_fake_the_repository_is_the_application_port(ledger) -> None:
    assert isinstance(InMemoryLedgerSearch(ledger), LedgerSearchInterface)


async def test_fake_no_criteria_returns_the_latest_events_oldest_first(
    ledger: InMemoryLedgerRepository, project_id: UUID
) -> None:
    events = await _seed(ledger, project_id)
    result = await InMemoryLedgerSearch(ledger).search(project_id, LedgerQuery())

    assert result.events == tuple(events)
    assert result.truncated is False


async def test_fake_the_limit_keeps_the_latest_and_says_older_ones_were_cut(
    ledger: InMemoryLedgerRepository, project_id: UUID
) -> None:
    await _seed(ledger, project_id)
    repo = InMemoryLedgerSearch(ledger)

    cut = await repo.search(project_id, LedgerQuery(limit=2))
    exact = await repo.search(project_id, LedgerQuery(limit=6))

    assert [e.seq for e in cut.events] == [5, 6]
    assert cut.truncated is True
    assert len(exact.events) == 6
    assert exact.truncated is False


async def test_fake_by_record_id(ledger: InMemoryLedgerRepository, project_id: UUID) -> None:
    events = await _seed(ledger, project_id)
    assert await _seqs(ledger, project_id, LedgerQuery(event_id=events[3].event_id)) == [4]
    assert await _seqs(ledger, project_id, LedgerQuery(event_id=uuid4())) == []


async def test_fake_a_digest_matches_every_record_with_that_payload(
    ledger: InMemoryLedgerRepository, project_id: UUID
) -> None:
    await _seed(ledger, project_id)
    empty = LedgerQuery(digest=Ledger.digest_event({}))
    assert await _seqs(ledger, project_id, empty) == [2, 5]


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
async def test_fake_by_actor(
    ledger: InMemoryLedgerRepository, project_id: UUID, actor: Actor, seqs: list[int]
) -> None:
    await _seed(ledger, project_id)
    assert await _seqs(ledger, project_id, LedgerQuery(actor=actor)) == seqs


async def test_fake_the_time_window_is_half_open(
    ledger: InMemoryLedgerRepository, project_id: UUID
) -> None:
    await _seed(ledger, project_id)
    window = LedgerQuery(since=T0 + timedelta(minutes=1), until=T0 + timedelta(minutes=3))
    assert await _seqs(ledger, project_id, window) == [2, 3]
    assert await _seqs(ledger, project_id, LedgerQuery(since=T0 + timedelta(minutes=5))) == [6]
    assert await _seqs(ledger, project_id, LedgerQuery(until=T0 + timedelta(minutes=1))) == [1]


async def test_fake_any_of_several_kinds(
    ledger: InMemoryLedgerRepository, project_id: UUID
) -> None:
    await _seed(ledger, project_id)
    findings = LedgerQuery(kinds=frozenset({EventKind.FINDING_RAISED, EventKind.FINDING_RESOLVED}))
    assert await _seqs(ledger, project_id, findings) == [5, 6]


async def test_fake_a_kind_a_newer_vibey_wrote_is_found_and_read_back(
    ledger: InMemoryLedgerRepository, project_id: UUID
) -> None:
    await _seed(ledger, project_id)
    payload = {"transcript_ref": "runs/1/t.jsonl"}
    newer = _draft(project_id, at=6, kind=UnrecognizedEventKind("FutureKindX"), payload=payload)
    await ledger.append(newer)

    everything = await InMemoryLedgerSearch(ledger).search(project_id, LedgerQuery())
    assert [event.seq for event in everything.events] == [1, 2, 3, 4, 5, 6, 7]
    assert everything.events[-1].kind == UnrecognizedEventKind("FutureKindX")

    by_kind = LedgerQuery(kinds=frozenset({UnrecognizedEventKind("FutureKindX")}))
    assert await _seqs(ledger, project_id, by_kind) == [7]
    # Exact: a case variant is another kind, and finds nothing.
    other_case = LedgerQuery(kinds=frozenset({UnrecognizedEventKind("futurekindx")}))
    assert await _seqs(ledger, project_id, other_case) == []


async def test_fake_text_is_case_insensitive(
    ledger: InMemoryLedgerRepository, project_id: UUID
) -> None:
    await _seed(ledger, project_id)
    assert await _seqs(ledger, project_id, LedgerQuery(text="goal")) == [1]
    assert await _seqs(ledger, project_id, LedgerQuery(text="nowhere")) == []


async def test_fake_wildcards_in_the_text_are_literal(
    ledger: InMemoryLedgerRepository, project_id: UUID
) -> None:
    await _seed(ledger, project_id)
    # Unescaped, "100%" would also match "1000 done", and "a_b" any "a?b".
    assert await _seqs(ledger, project_id, LedgerQuery(text="100%")) == [3]
    assert await _seqs(ledger, project_id, LedgerQuery(text="a_b")) == [6]


async def test_fake_a_hostile_needle_is_just_text(
    ledger: InMemoryLedgerRepository, project_id: UUID
) -> None:
    await _seed(ledger, project_id)
    hostile = LedgerQuery(text="'); DELETE FROM project; --")
    assert await _seqs(ledger, project_id, hostile) == []
    assert len(await _seqs(ledger, project_id, LedgerQuery())) == 6


async def test_fake_criteria_combine_with_and(
    ledger: InMemoryLedgerRepository, project_id: UUID
) -> None:
    await _seed(ledger, project_id)
    query = LedgerQuery(actor=Actor(ActorScope.ENGINE, "claudeloop"), text="done")
    assert await _seqs(ledger, project_id, query) == [4]


async def test_fake_a_search_never_crosses_into_another_project(
    ledger: InMemoryLedgerRepository, project_id: UUID
) -> None:
    await _seed(ledger, project_id)
    other_id = uuid4()
    await _seed(ledger, other_id)

    everything = await InMemoryLedgerSearch(ledger).search(
        project_id, LedgerQuery(digest=Ledger.digest_event({}))
    )
    assert {e.project_id for e in everything.events} == {project_id}


def _payload_draft(project_id: UUID, at: int, payload: Mapping[str, object]) -> LedgerEventDraft:
    return _draft(project_id, at=at, payload=payload)


async def test_fake_text_match_is_case_insensitive_and_literal(
    ledger: InMemoryLedgerRepository, project_id: UUID
) -> None:
    await ledger.append(_payload_draft(project_id, 0, {"note": "Fifty% of A_B"}))
    await ledger.append(_payload_draft(project_id, 1, {"note": "Fifty of AxB"}))

    assert await _seqs(ledger, project_id, LedgerQuery(text="FIFTY%")) == [1]
    assert await _seqs(ledger, project_id, LedgerQuery(text="a_b")) == [1]


def test_fake_jsonb_text_orders_keys_like_postgres() -> None:
    render = InMemoryLedgerSearch.jsonb_text

    assert render({"bb": 1, "a": [True, None]}) == '{"a": [true, null], "bb": 1}'
    # A numeric has no negative zero.
    assert render(-0.0) == "0.0"
    # By length in bytes, then by the bytes: two-byte "é" sorts after "z".
    assert render({"é": 1, "z": 2, "aa": False}) == '{"z": 2, "aa": false, "é": 1}'
    assert render(['q"uo\\te\n', 1.5, 1e-07, 1e20]) == (
        '["q\\"uo\\\\te\\n", 1.5, 0.0000001, 100000000000000000000]'
    )


async def test_fake_limit_keeps_the_newest_and_reports_truncation(
    ledger: InMemoryLedgerRepository, project_id: UUID
) -> None:
    await _seed(ledger, project_id)

    result = await InMemoryLedgerSearch(ledger).search(project_id, LedgerQuery(limit=3))

    assert [event.seq for event in result.events] == [4, 5, 6]
    assert result.truncated is True
