# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`HubService.digest` (ADR-0108): composed from the reads the CLI already makes, never its own query."""

from __future__ import annotations

from dataclasses import replace
from typing import Any
from uuid import UUID, uuid4

import pytest

from tests.application.test_hub_service import (
    AT,
    EVERYTHING,
    NOTHING,
    Answers,
    Budgets,
    Documents,
    Lifecycle,
    Lookup,
    Probes,
    Queue,
    Range,
    World,
    _gate,
    _project,
)
from vibey.application.engine.contracts.hub_principal import HubPrincipal
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.contracts.queue_entry import QueueEntry
from vibey.application.engine.services.hub_service import HubService
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.hub_forbidden import HubForbidden
from vibey.domain.engine.models.hub_scope import HubScope
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.ledger_search_result import LedgerSearchResult
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.unknown_project import UnknownProject
from vibey.domain.engine.models.unrecognized_phase import UnrecognizedPhase
from vibey.domain.engine.services.hub_digest import HubDigest

VIEW_ONLY = HubPrincipal(name="viewer", scopes=frozenset({HubScope.VIEW}))


def _job(state: JobState, kind: str = "build_item") -> JobRecord:
    return JobRecord(
        id=uuid4(),
        project_id=uuid4(),
        cycle=1,
        phase=Phase.BUILD,
        kind=kind,
        state=state,
        priority=0,
        work_item_id=None,
        payload={},
        requirement={},
        idempotency_key=str(uuid4()),
        attempts=0,
        max_attempts=3,
        run_after=AT,
        lease_owner=None,
        lease_expires_at=None,
        assigned_engine=None,
        last_error=None,
        created_at=AT,
        updated_at=AT,
    )


def _event(kind: EventKind, payload: dict[str, object] | None = None) -> LedgerEvent:
    return LedgerEvent(
        event_id=uuid4(),
        project_id=uuid4(),
        cycle=1,
        phase=Phase.BUILD,
        seq=1,
        kind=kind,
        engine_id=None,
        job_id=None,
        causation_id=None,
        correlation_id=uuid4(),
        provenance=Provenance.TRUSTED,
        produced_at=AT,
        payload=payload or {},
        digest="0" * 64,
    )


class WorldQueue(Queue):
    def __init__(self, world: World, entries: list[QueueEntry]) -> None:
        super().__init__(world)
        self._entries = tuple(entries)

    async def queue(self, project_id: UUID) -> Any:
        await super().queue(project_id)
        return self._entries


class WorldLedger:
    def __init__(self, world: World, events: list[LedgerEvent]) -> None:
        self._world = world
        self._events = tuple(events)

    async def search(self, project_id: UUID, query: Any) -> Any:
        self._world.asked.append(("search", query))
        return LedgerSearchResult(events=self._events, truncated=False)


def _service(
    world: World,
    entries: list[QueueEntry] | None = None,
    events: list[LedgerEvent] | None = None,
) -> HubService:
    return HubService(
        projects=world,
        gates=world,  # type: ignore[arg-type]
        gate_lookup=Lookup(world),
        gate_answers=Answers(world),
        budgets=Budgets(world),
        queue=WorldQueue(world, entries or []),
        ledger=WorldLedger(world, events or []),  # type: ignore[arg-type]
        ledger_range=Range(world),
        documents=Documents(),
        probes=Probes(),
        lifecycle=Lifecycle(world),
    )


async def test_a_named_project_is_read_from_the_services_the_cli_uses() -> None:
    world = World()
    project = _project("pizza")
    world.projects = [project]
    gate = _gate(project, kind="budget_exhausted")
    world.gates = [gate, _gate(_project("other"))]
    service = _service(
        world,
        entries=[
            QueueEntry(_job(JobState.LEASED, "verify")),
            QueueEntry(_job(JobState.READY)),
        ],
        events=[
            _event(EventKind.FINDING_RAISED),
            _event(EventKind.PHASE_TRANSITIONED, {"from": "build", "to": "review"}),
            _event(EventKind.GATE_ANSWERED, {"to": 7}),
        ],
    )
    document = await service.digest(VIEW_ONLY, project.project_id)
    assert isinstance(document, dict)
    assert document["project"]["name"] == "pizza"  # type: ignore[index]
    assert document["project"]["phase"] == "build"  # type: ignore[index]
    assert document["work"] == {  # type: ignore[comparison-overlap]
        "running": 1,
        "queued": 1,
        "waiting": 0,
        "running_kinds": ["verify"],
    }
    assert [item["what"] for item in document["recent"]] == [  # type: ignore[index]
        "review raised a finding",
        "the project changed phase, now in review",
        "a gate was answered",
    ]
    # Only this project's gate, and it spends money: the exact host command is said.
    assert document["open_gates"] == 1
    assert f"`vibey answer {gate.gate_id}`" in str(document["text"])
    queries = [what for name, what in world.asked if name == "search"]
    assert queries[0].kinds == frozenset(HubDigest.NOTABLE_EVENTS)
    assert queries[0].limit == HubDigest.DIGEST_EVENT_LIMIT


async def test_no_project_id_reads_the_newest_project() -> None:
    world = World()
    world.projects = [_project("newest"), _project("older")]
    document = await _service(world).digest(EVERYTHING, None)
    assert document["project"]["name"] == "newest"  # type: ignore[index]


async def test_a_hub_with_no_project_says_so_instead_of_failing() -> None:
    document = await _service(World()).digest(EVERYTHING, None)
    assert document["project"] is None  # type: ignore[index]
    assert "no project yet" in str(document["text"])  # type: ignore[index]


async def test_a_project_that_does_not_exist_is_unknown() -> None:
    with pytest.raises(UnknownProject):
        await _service(World()).digest(EVERYTHING, uuid4())


async def test_a_stored_phase_this_vibey_does_not_know_is_read_not_refused() -> None:
    world = World()
    project = replace(_project("future"), phase=UnrecognizedPhase("from_the_future"))
    world.projects = [project]
    document = await _service(world).digest(EVERYTHING, project.project_id)
    assert document["project"]["phase"] == "from_the_future"  # type: ignore[index]
    assert "a phase this vibey does not know" in str(document["text"])  # type: ignore[index]


async def test_the_digest_needs_view_before_anything_is_read() -> None:
    world = World()
    project = _project()
    world.projects = [project]
    with pytest.raises(HubForbidden):
        await _service(world).digest(NOTHING, project.project_id)
    with pytest.raises(HubForbidden):
        await _service(world).digest(NOTHING, None)
    assert world.asked == []


async def test_chat_says_how_it_is_going_in_the_digests_own_sentences() -> None:
    world = World()
    project = _project("pizza")
    world.projects = [project]
    service = _service(world)
    for message in ("how is it going?", "/digest", "progress"):
        turn = await service.chat(EVERYTHING, message)
        assert turn["tool_calls"][0]["name"] == "vibey_digest"
        assert turn["tool_calls"][0]["arguments"] == {}
        assert str(turn["reply"]).startswith("pizza is in build, which runs on its own")
    selected = await service.chat(EVERYTHING, "/digest", project_id=project.project_id)
    assert selected["tool_calls"][0]["arguments"] == {"project_id": str(project.project_id)}
    assert selected["project_id"] == str(project.project_id)
