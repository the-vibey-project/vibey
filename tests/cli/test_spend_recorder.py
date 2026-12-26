# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A DESIGN spend joins its delivery and names the engine that ran (#845)."""

from uuid import UUID, uuid4

import pytest

from tests.fakes.ledger_repository import InMemoryLedgerRepository
from vibey.cli.engine.controllers.main import Main
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.delivery_correlation import DeliveryCorrelation


async def _spend(ledger: InMemoryLedgerRepository, project_id: UUID, engine_id: EngineId) -> None:
    record = Main._build_spend_recorder(ledger, project_id, 1, Phase.DESIGN, engine_id=engine_id)
    await record(2, 0.5)


async def test_design_spend_joins_its_delivery() -> None:
    ledger = InMemoryLedgerRepository(projects=None)
    project_id = uuid4()

    await _spend(ledger, project_id, EngineId.CLAUDELOOP)

    (event,) = await ledger.all_for_project(project_id)
    assert event.kind is EventKind.BUDGET_SPENT
    assert event.payload == {"turns": 2, "dollars": 0.5}
    assert event.correlation_id == DeliveryCorrelation().for_project(project_id).value


@pytest.mark.parametrize("engine_id", [EngineId.CLAUDELOOP, EngineId.CODEXLOOP])
async def test_design_spend_names_the_engine_that_ran(engine_id: EngineId) -> None:
    ledger = InMemoryLedgerRepository(projects=None)
    project_id = uuid4()

    await _spend(ledger, project_id, engine_id)

    (event,) = await ledger.all_for_project(project_id)
    assert event.engine_id == engine_id


async def test_two_recorders_for_one_project_share_the_correlation() -> None:
    ledger = InMemoryLedgerRepository(projects=None)
    project_id = uuid4()

    await _spend(ledger, project_id, EngineId.CLAUDELOOP)
    await _spend(ledger, project_id, EngineId.CLAUDELOOP)

    first, second = await ledger.all_for_project(project_id)
    assert first.correlation_id == second.correlation_id
