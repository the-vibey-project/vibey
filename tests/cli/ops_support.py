# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What the in-memory operational command tests share (#427): a fresh app, the invocation and
the projects they read."""

from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from click.testing import Result
from typer.testing import CliRunner

from tests.fakes.app import InMemoryApp
from vibey.application.engine.contracts.engine_health_record import EngineHealthRecord
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.cli.engine.controllers.main import Main
from vibey.domain.engine.models.circuit_state import CircuitState
from vibey.domain.engine.models.cost_boundary import CostBoundary
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.identity_authority import IdentityAuthority
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.recovery_policy import RecoveryPolicy
from vibey.domain.engine.models.topology_config import TopologyConfig
from vibey.domain.engine.models.verification_contract import VerificationContract
from vibey.domain.engine.services.azure_target_scope import AzureTargetScope
from vibey.domain.engine.services.deployment_spec import DeploymentSpec
from vibey.domain.engine.services.job import Job
from vibey.domain.engine.services.ledger import Ledger
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft


@pytest.fixture
def memory_app() -> InMemoryApp:
    return InMemoryApp()


def invoke(app: InMemoryApp, args: list[str], **collaborators: Any) -> Result:
    """Runs `vibey ARGS` over `app`; `collaborators` are further `CliComposition` fields."""
    runner = CliRunner(env={"_TYPER_FORCE_DISABLE_TERMINAL": "1"})
    return runner.invoke(Main.app, args, obj=app.composition(**collaborators))


def _healthy(project_id: UUID, *, cost: float, selected: int) -> EngineHealthRecord:
    return EngineHealthRecord(
        project_id=project_id,
        engine_id=EngineId.CLAUDELOOP,
        installed=True,
        version="1.0.0",
        conformance_ok=True,
        conformance_at=datetime.now(UTC),
        auth_ok_at=datetime.now(UTC),
        circuit=CircuitState.CLOSED,
        capacity_state=None,
        resets_at=None,
        probe_next_at=None,
        probe_attempt=0,
        consecutive_fail=0,
        ewma_failure=0.0,
        cost_usd_cycle=cost,
        selected_count=selected,
    )


async def seed_status_project(app: InMemoryApp, repo: Path) -> UUID:
    async with app.open_app() as resources:
        project = await resources.projects.create(
            "ops-status-proj",
            repo,
            max_cycles=5,
            config={"project": {"name": "ops-status-proj"}},
        )
        await resources.engine_health_repo.upsert(
            _healthy(project.project_id, cost=1.50, selected=3)
        )
        await resources.jobs.enqueue(
            EnqueueRequest(
                project_id=project.project_id,
                cycle=project.cycle,
                phase=Phase.INTAKE,
                kind="design.interview",
                idempotency_key=Job.idempotency_key(
                    project.project_id, project.cycle, "design.interview", "1"
                ),
                requirement={},
            )
        )
        return project.project_id


async def seed_engines_project(app: InMemoryApp, repo: Path) -> UUID:
    async with app.open_app() as resources:
        project = await resources.projects.create(
            "ops-engines-proj",
            repo,
            max_cycles=5,
            config={"project": {"name": "ops-engines-proj"}},
        )
        await resources.engine_health_repo.upsert(
            _healthy(project.project_id, cost=2.00, selected=5)
        )
        return project.project_id


def _draft(
    project_id: UUID,
    cycle: int,
    phase: Phase,
    kind: EventKind,
    payload: dict[str, object],
    digest: str,
) -> LedgerEventDraft:
    return LedgerEventDraft(
        project_id=project_id,
        cycle=cycle,
        phase=phase,
        kind=kind,
        engine_id=None,
        job_id=None,
        causation_id=None,
        correlation_id=project_id,
        provenance=Provenance.TRUSTED,
        produced_at=datetime.now(UTC),
        payload=payload,
        digest=digest,
    )


async def seed_cost_project(
    app: InMemoryApp, repo: Path, config: dict[str, object] | None = None
) -> UUID:
    """A project whose spend is in the ledger -- $2.50 over one BUILD turn and
    $0.75 over one DESIGN turn -- while its engine_health row still says $0,
    the way it does in production today (issue #209)."""
    async with app.open_app() as resources:
        project = await resources.projects.create(
            "ops-cost-proj",
            repo,
            max_cycles=5,
            config={"project": {"name": "ops-cost-proj"}, **(config or {})},
        )
        await resources.engine_health_repo.upsert(
            _healthy(project.project_id, cost=0.0, selected=4)
        )
        spend: tuple[tuple[Phase, EventKind, dict[str, object]], ...] = (
            (Phase.BUILD, EventKind.TURN_COMPLETED, {"verdict": "Done", "cost_usd": 2.5}),
            (Phase.DESIGN, EventKind.BUDGET_SPENT, {"dollars": 0.75, "turns": 1}),
        )
        for n, (phase, kind, payload) in enumerate(spend):
            await resources.ledger.append(
                _draft(project.project_id, project.cycle, phase, kind, payload, f"cost-digest-{n}")
            )
        return project.project_id


async def seed_ledger_project(app: InMemoryApp, repo: Path) -> UUID:
    async with app.open_app() as resources:
        project = await resources.projects.create(
            "ops-ledger-proj",
            repo,
            max_cycles=5,
            config={"project": {"name": "ops-ledger-proj"}},
        )
        for digest, kind, payload in (
            (
                "test-digest-1",
                EventKind.QUESTION_ASKED,
                {"question_id": "q1", "text": "What is the goal?"},
            ),
            (
                "test-digest-2",
                EventKind.ANSWER_GIVEN,
                {"question_id": "q1", "answer": "Build a notes app"},
            ),
        ):
            await resources.ledger.append(
                _draft(project.project_id, project.cycle, Phase.INTAKE, kind, payload, digest)
            )
        return project.project_id


async def seed_ledger_project_with_a_newer_kind(app: InMemoryApp, repo: Path) -> UUID:
    project_id = await seed_ledger_project(app, repo)
    newer = Ledger.event_kind_parser().parse("FutureKindX")
    # Straight to the in-memory ledger: a newer vibey wrote this row, not this one's port.
    await app.factory.persistence.ledger.append(
        _draft(project_id, 1, Phase.INTAKE, newer, {}, "test-digest-3")  # type: ignore[arg-type]
    )
    return project_id


async def seed_deploy_project(app: InMemoryApp, repo: Path) -> UUID:
    async with app.open_app() as resources:
        return await seed_deploy_project_in(resources, repo)


async def seed_deploy_project_in(resources: AppResources, repo: Path) -> UUID:
    project = await resources.projects.create(
        "deploy-cli-proj",
        repo,
        max_cycles=5,
        config={
            "project": {"name": "deploy-cli-proj"},
            "deployment": {
                "provider": "azure",
                "target": "container_app",
                "environment": "dev",
                "resource_group": "rg-test",
                "region": "eastus",
            },
        },
    )
    # Advance project to DEPLOY_EXECUTE
    await resources.projects.transition(
        project.project_id, expected=Phase.INTAKE, to=Phase.DEPLOY_DESIGN
    )
    await resources.projects.transition(
        project.project_id, expected=Phase.DEPLOY_DESIGN, to=Phase.DEPLOY_EXECUTE
    )

    # Record deployment spec and artifact in ledger
    target = AzureTargetScope("tenant-1", "sub-1", "rg-test", "dev", "eastus")
    identity = IdentityAuthority("workload_identity", "id-1", ("Contributor",))
    topology = TopologyConfig("container_app", "bicep", "Standard_B1s")
    recovery = RecoveryPolicy("revision", True)
    verification = VerificationContract("/health", ("curl /health",), 30)
    cost = CostBoundary(100.0, 10.0)
    spec = DeploymentSpec(
        "spec-cli",
        "1.0",
        target,
        identity,
        topology,
        recovery,
        verification,
        cost,
    )

    payload_spec = {
        "decision": "deployment_spec_accepted",
        "spec_id": spec.spec_id,
        "scope_digest": spec.scope_digest(),
        "monthly_budget": spec.cost_boundary.max_monthly_budget_usd,
    }
    await resources.ledger.append(
        LedgerEventDraft(
            project_id=project.project_id,
            cycle=project.cycle,
            phase=Phase.DEPLOY_DESIGN,
            kind=EventKind.DECISION_RECORDED,
            engine_id=None,
            job_id=None,
            causation_id=None,
            correlation_id=project.project_id,
            provenance=Provenance.TRUSTED,
            produced_at=datetime.now(UTC),
            payload=payload_spec,
            digest=Ledger.digest_event(payload_spec),
        )
    )

    payload_dep = {
        "artifact_type": "deployment_verification",
        "deployment_id": "dep-cli-123",
        "outputs": {"endpoint": "https://deploy-cli-proj.azurecontainerapps.io"},
    }
    await resources.ledger.append(
        LedgerEventDraft(
            project_id=project.project_id,
            cycle=project.cycle,
            phase=Phase.DEPLOY_EXECUTE,
            kind=EventKind.ARTIFACT_PRODUCED,
            engine_id=None,
            job_id=None,
            causation_id=None,
            correlation_id=project.project_id,
            provenance=Provenance.TRUSTED,
            produced_at=datetime.now(UTC),
            payload=payload_dep,
            digest=Ledger.digest_event(payload_dep),
        )
    )

    return project.project_id
