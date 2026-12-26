# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The estimate's paid dollars are the spend `vibey cost` reports for the same cycle (#1559)."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

import pytest

from tests.infrastructure.gh.test_operation_estimate import _estimator, _services
from tests.infrastructure.gh.test_operation_estimate import repo as repo  # noqa: F401
from vibey.application.engine.services.ledger_budget_source import LedgerBudgetSource
from vibey.cli.engine.services.ledger_export_command import LedgerExportCommand
from vibey.cli.gh.services.cli import Cli
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.ledger import Ledger
from vibey.infrastructure.gh.services.billing_ledger_reader import BillingLedgerReader

PROJECT = UUID(int=1)
T0 = datetime(2026, 12, 1, tzinfo=UTC)

# (cycle, kind, engine, payload): two cycles of paid turns, a grant adjustment and a local turn.
SPEND = (
    (1, EventKind.TURN_COMPLETED, EngineId.CLAUDELOOP, {"cost_usd": 9.0}),
    (2, EventKind.TURN_COMPLETED, EngineId.CLAUDELOOP, {"cost_usd": 2.5}),
    (2, EventKind.BUDGET_SPENT, EngineId.CODEXLOOP, {"dollars": 1.25, "turns": 3}),
    (2, EventKind.TURN_COMPLETED, EngineId.CLAUDELOOP, {"cost_usd": True}),
    (
        2,
        EventKind.TURN_COMPLETED,
        EngineId.QWENLOOP,
        {"model_ms": 900, "server_timings": {"prompt_ms": 500, "predicted_ms": 1500}},
    ),
)


def _events() -> tuple[LedgerEvent, ...]:
    return tuple(
        LedgerEvent(
            event_id=UUID(int=100 + seq),
            project_id=PROJECT,
            cycle=cycle,
            phase=Phase.BUILD,
            seq=seq,
            kind=kind,
            engine_id=engine,
            job_id=None,
            causation_id=None,
            correlation_id=PROJECT,
            provenance=Provenance.AGENT,
            produced_at=T0 + timedelta(seconds=seq),
            payload=payload,
            digest=Ledger.digest_event(payload),
        )
        for seq, (cycle, kind, engine, payload) in enumerate(SPEND, 1)
    )


class _Ledger:
    async def all_for_project(self, project_id: UUID) -> tuple[LedgerEvent, ...]:
        return _events()


class _Projects:
    async def get(self, project_id: UUID) -> object:
        return type("Project", (), {"project_id": project_id, "name": "billing"})()


@asynccontextmanager
async def _app() -> AsyncIterator[object]:
    yield type("Resources", (), {"projects": _Projects(), "ledger": _Ledger()})()


def _export(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    asyncio.run(LedgerExportCommand(open_app=_app).run(PROJECT, path, billing=True))
    return path


@pytest.mark.parametrize("cycle", [1, 2])
def test_paid_dollars_equal_the_cycle_spend_vibey_cost_reports(tmp_path, cycle: int) -> None:
    path = _export(tmp_path / "billing.jsonl")
    reported = asyncio.run(LedgerBudgetSource(_Ledger()).current(PROJECT, cycle))
    cost = _estimator(billing_ledger=path, billing_cycle=cycle).estimate("develop").cost
    assert cost.paid_dollars == reported.dollars_spent
    assert cost.cycle == cycle and cost.as_dict()["cycle"] == cycle
    assert f"cycle {cycle}" in cost.describe()


def test_each_lane_is_null_with_its_reason_when_unmeasured(tmp_path) -> None:
    path = _export(tmp_path / "billing.jsonl")
    local_missing = _estimator(billing_ledger=path, billing_cycle=1).estimate("develop").cost
    assert local_missing.as_dict()["generation_seconds"] is None
    assert local_missing.as_dict()["generation_reason"] == "no timed local turn was read"
    assert local_missing.as_dict()["paid_reason"] is None

    empty = _estimator(billing_ledger=path, billing_cycle=7).estimate("develop").cost
    reason = "billing ledger has no record for cycle 7"
    assert empty.paid_dollars is None and empty.generation_seconds is None
    assert empty.as_dict()["paid_reason"] == empty.as_dict()["generation_reason"] == reason
    assert _estimator().estimate("develop").cost.as_dict()["paid_reason"] == (
        "no billing ledger was given to this estimate"
    )


def test_a_record_with_no_cycle_is_named_not_counted(tmp_path) -> None:
    path = tmp_path / "old.jsonl"
    path.write_text(
        '{"kind": "BudgetSpent", "payload": {"dollars": 4}}\n'
        '{"kind": "BudgetSpent", "cycle": 2, "payload": {"dollars": 1}}\n',
        encoding="utf-8",
    )
    snapshot = BillingLedgerReader().read(path, cycle=2)
    assert snapshot.usage.dollars == 1.0
    assert snapshot.problems == (
        "billing ledger: 1 record(s) carry no cycle and are left out of cycle 2",
    )


def test_the_command_scopes_the_cost_to_a_cycle(repo, capsys) -> None:
    root, _, runner = repo
    _export(root / ".vibey" / "billing-ledger.jsonl")
    assert (
        Cli.main(["estimate", "--operation", "develop", "--cycle", "2"], services=_services(runner))
        == 3
    )
    assert "paid lane $3.75, local lane 2.0 generation-seconds" in capsys.readouterr().out
