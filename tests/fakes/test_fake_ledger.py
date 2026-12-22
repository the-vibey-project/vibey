# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The ledger fake's test controls and the views over it (#407).

What the ledger itself does is held to PostgreSQL by tests/contracts.
"""

from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest

from tests.fakes.ledger import LedgerViews
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.projects import InMemoryProjectRepository
from vibey.application.engine.contracts.engine_event import EngineEvent
from vibey.application.engine.models.design_event import DesignEvent
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft

NOW = datetime(2026, 8, 15, tzinfo=UTC)


def _draft(project_id, **payload: object) -> LedgerEventDraft:
    return LedgerEventDraft(
        project_id=project_id,
        cycle=1,
        phase=Phase.DESIGN,
        kind=EventKind.ARTIFACT_PRODUCED,
        engine_id=None,
        job_id=None,
        causation_id=None,
        correlation_id=uuid4(),
        provenance=Provenance.TRUSTED,
        produced_at=NOW,
        payload=payload,
        digest="not the stored digest",
    )


async def test_a_failed_append_stores_nothing() -> None:
    ledger, project = InMemoryLedgerRepository(None), uuid4()
    ledger.fail_next_append(RuntimeError("down"))

    with pytest.raises(RuntimeError, match="down"):
        await ledger.append(_draft(project))

    assert ledger.events == ()
    assert (await ledger.append(_draft(project))).seq == 1


async def test_the_real_build_view_writes_through_the_fake() -> None:
    ledger = InMemoryLedgerRepository(None)
    project = uuid4()

    await LedgerViews.build(ledger).record(
        project_id=project,
        cycle=1,
        job_id=uuid4(),
        engine_id=None,
        correlation_id=uuid4(),
        event=EngineEvent(kind="TurnCompleted", at=NOW, payload={}),
    )

    assert [(e.phase, e.kind) for e in ledger.events] == [(Phase.BUILD, EventKind.TURN_COMPLETED)]


async def test_the_real_design_view_reads_back_design_events() -> None:
    ledger, project = InMemoryLedgerRepository(None), uuid4()
    design = LedgerViews.design(ledger)
    event = DesignEvent(
        kind=EventKind.ARTIFACT_PRODUCED,
        provenance=Provenance.AGENT,
        produced_at=NOW,
        payload={"a": 1},
    )

    await design.append(project, 1, None, None, event)
    await LedgerViews.review(ledger).append_event(
        project, 1, uuid4(), EventKind.ARTIFACT_PRODUCED, {}
    )

    assert await design.all_for_project(project) == (event,)


async def test_the_deploy_review_view_labels_its_phase() -> None:
    ledger = InMemoryLedgerRepository(None)

    await LedgerViews.deploy_review(ledger).append_event(
        uuid4(), 1, uuid4(), EventKind.ARTIFACT_PRODUCED, {}
    )

    assert ledger.events[0].phase is Phase.DEPLOY_REVIEW


async def test_the_project_fake_ledgers_its_transitions(tmp_path: Path) -> None:
    ledger = InMemoryLedgerRepository(None)
    projects = InMemoryProjectRepository(ledger=ledger)
    record = await projects.create("p", tmp_path, max_cycles=3, config={})

    await projects.transition(record.project_id, expected=Phase.INTAKE, to=Phase.DESIGN)

    assert [e.kind for e in ledger.events] == [EventKind.PHASE_TRANSITIONED]


async def test_rows_already_on_the_ledger_are_read_back_as_they_are() -> None:
    project = uuid4()
    stored = await InMemoryLedgerRepository(None).append(_draft(project))

    ledger = InMemoryLedgerRepository(stored=(stored,))

    assert await ledger.all_for_project(project) == (stored,)
    assert (await ledger.append(_draft(project))).seq == 2
