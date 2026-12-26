# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The deploy.plan job: evaluate the deployment plan and record it, mutating nothing (#507)."""

from dataclasses import replace
from uuid import uuid4

import pytest

from tests.fakes.deploy import FaultyCloudClient
from tests.fakes.ledger import LedgerViews
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.queue import make_job
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.deploy_step import DeployStep
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.deploy_plan_handler import DeployPlanHandler
from vibey.application.engine.services.deployment_plan_evaluator import DeploymentPlanEvaluator
from vibey.application.engine.services.deployment_plan_report import DeploymentPlanReport
from vibey.application.engine.services.interfaces.deploy_plan_handler_interface import (
    DeployPlanHandlerInterface,
)
from vibey.application.engine.services.interfaces.deployment_plan_evaluator_interface import (
    DeploymentPlanEvaluatorInterface,
)
from vibey.application.engine.services.interfaces.deployment_plan_report_interface import (
    DeploymentPlanReportInterface,
)
from vibey.domain.engine.models.change_action import ChangeAction
from vibey.domain.engine.models.cost_boundary import CostBoundary
from vibey.domain.engine.models.deployment_failure_class import DeploymentFailureClass
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.identity_authority import IdentityAuthority
from vibey.domain.engine.models.normalized_resource_change import NormalizedResourceChange
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.recovery_policy import RecoveryPolicy
from vibey.domain.engine.models.topology_config import TopologyConfig
from vibey.domain.engine.models.verification_contract import VerificationContract
from vibey.domain.engine.services.azure_target_scope import AzureTargetScope
from vibey.domain.engine.services.deployment import Deployment
from vibey.domain.engine.services.deployment_spec import DeploymentSpec
from vibey.infrastructure.engine.services.azure_cli_adapter import AzureCliAdapter

BOUNDARY = CostBoundary(100.0, 10.0)
SPEC = DeploymentSpec(
    "spec-plan",
    "1",
    AzureTargetScope("t", "s", "rg-plan", "dev", "RegionOne"),
    IdentityAuthority("managed_identity", "p"),
    TopologyConfig("container_app", "heat", "m1.small"),
    RecoveryPolicy("canary"),
    VerificationContract(),
    BOUNDARY,
)


def _job(phase: Phase = Phase.DEPLOY_DESIGN, *, kind: str = "deploy.plan") -> JobRecord:
    return replace(make_job(uuid4()), kind=kind, phase=phase)


def _handler(
    ledger: InMemoryLedgerRepository,
    *,
    client: FaultyCloudClient | AzureCliAdapter | None = None,
    spec: DeploymentSpec | None = SPEC,
) -> DeployPlanHandler:
    return DeployPlanHandler(
        ledgers={
            Phase.DEPLOY_DESIGN: LedgerViews.deploy_design(ledger),
            Phase.DEPLOY_REVIEW: LedgerViews.deploy_review(ledger),
        },
        cloud_client=client or FaultyCloudClient(),
        spec_provider=lambda _project_id: spec,
    )


async def test_a_previewable_first_deploy_is_safe_and_recorded() -> None:
    ledger, client, job = InMemoryLedgerRepository(projects=None), FaultyCloudClient(), _job()

    outcome = await _handler(ledger, client=client).handle(job)

    [event] = await ledger.all_for_project(job.project_id)
    assert event.kind is EventKind.DECISION_RECORDED
    assert event.payload["decision"] == "deployment_plan_evaluated"
    assert event.payload["previewed"] is True
    assert event.payload["changes"] == [
        {"resource_id": "spec-plan", "resource_type": "vibey/deployment", "action": "create"}
    ]
    assert event.payload["is_safe_for_automated_apply"] is True
    assert event.payload["cost_estimated"] is False
    assert event.payload["scope_digest"] == SPEC.scope_digest()
    assert isinstance(outcome, Success)
    assert outcome.result["status"] == "planned"
    assert outcome.result["safe_for_apply"] is True
    assert client.steps_run == [DeployStep.DISCOVER, DeployStep.PLAN]


async def test_a_client_that_cannot_preview_is_unknown_not_safe() -> None:
    ledger, job = InMemoryLedgerRepository(projects=None), _job()

    outcome = await _handler(ledger, client=AzureCliAdapter()).handle(job)

    [event] = await ledger.all_for_project(job.project_id)
    assert event.payload["decision"] == "deployment_plan_unknown"
    assert event.payload["reason"] == "the AzureCliAdapter cloud client cannot preview a plan"
    assert "changes" not in event.payload
    assert isinstance(outcome, Success)
    assert (outcome.result["status"], outcome.result["safe_for_apply"]) == ("unknown", False)


async def test_a_missing_spec_is_recorded_and_not_retried() -> None:
    ledger, job = InMemoryLedgerRepository(projects=None), _job()

    outcome = await _handler(ledger, spec=None).handle(job)

    assert outcome == Success({"status": "no_spec"})
    [event] = await ledger.all_for_project(job.project_id)
    assert event.payload["decision"] == "deployment_plan_unknown"
    assert event.payload["reason"] == "no deployment spec has been synthesized"


async def test_no_spec_provider_is_the_same_as_no_spec() -> None:
    ledger, job = InMemoryLedgerRepository(projects=None), _job()
    handler = DeployPlanHandler(
        ledgers={Phase.DEPLOY_DESIGN: LedgerViews.deploy_design(ledger)},
        cloud_client=FaultyCloudClient(),
    )

    assert await handler.handle(job) == Success({"status": "no_spec"})


async def test_the_event_lands_in_the_jobs_phase() -> None:
    ledger, job = InMemoryLedgerRepository(projects=None), _job(Phase.DEPLOY_REVIEW)

    await _handler(ledger).handle(job)

    [event] = await ledger.all_for_project(job.project_id)
    assert event.phase is Phase.DEPLOY_REVIEW


@pytest.mark.parametrize(
    ("job", "reason"),
    [
        (_job(Phase.DEPLOY_EXECUTE), "no ledger for phase"),
        (_job(kind="deploy.execute"), "expected deploy.plan job"),
    ],
)
async def test_what_is_our_bug_fails_and_appends_nothing(job: JobRecord, reason: str) -> None:
    ledger = InMemoryLedgerRepository(projects=None)

    outcome = await _handler(ledger).handle(job)

    assert isinstance(outcome, Failure)
    assert outcome.failure_class is FailureClass.VIBEY
    assert reason in outcome.detail
    assert await ledger.all_for_project(job.project_id) == ()


async def test_a_discovery_failure_propagates() -> None:
    ledger, job = InMemoryLedgerRepository(projects=None), _job()
    client = FaultyCloudClient(fail_at=DeployStep.DISCOVER)

    with pytest.raises(RuntimeError, match="cloud failure"):
        await _handler(ledger, client=client).handle(job)

    assert await ledger.all_for_project(job.project_id) == ()


def _report(*changes: NormalizedResourceChange, previewed: bool = True) -> DeploymentPlanReport:
    return DeploymentPlanReport(
        spec_id="spec-plan",
        scope_digest="digest",
        provider="azure",
        existing_resources=0,
        previewed=previewed,
        evaluation=Deployment.evaluate_iac_plan(changes, BOUNDARY) if previewed else None,
        reason="" if previewed else "because",
    )


def _change(action: ChangeAction, cost: float = 0.0) -> NormalizedResourceChange:
    return NormalizedResourceChange("r", "t", action, cost)


def test_report_blocking_class_and_summary() -> None:
    destructive = _report(_change(ChangeAction.DELETE))
    assert destructive.blocking_class() is DeploymentFailureClass.DESTRUCTIVE_DATA_MIGRATION
    assert "1 delete" in destructive.summary() and "blocked:" in destructive.summary()

    costly = _report(_change(ChangeAction.CREATE, 500.0))
    assert costly.blocking_class() is DeploymentFailureClass.CAP_EXHAUSTED

    unknown = _report(previewed=False)
    assert unknown.blocking_class() is DeploymentFailureClass.AMBIGUOUS_CONFIGURATION
    assert unknown.summary() == "plan unknown: because"
    assert unknown.safe_for_apply is False

    safe = _report(_change(ChangeAction.MODIFY), _change(ChangeAction.NO_CHANGE))
    assert safe.blocking_class() is None
    assert safe.summary() == (
        "plan: 2 change(s) — 0 create, 1 modify, 0 delete, 1 unchanged; cost not estimated"
    )


def test_the_classes_satisfy_their_interfaces() -> None:
    assert isinstance(_report(), DeploymentPlanReportInterface)
    assert isinstance(DeploymentPlanEvaluator(), DeploymentPlanEvaluatorInterface)
    assert isinstance(_handler(InMemoryLedgerRepository(projects=None)), DeployPlanHandlerInterface)
