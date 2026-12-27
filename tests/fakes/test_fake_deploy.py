# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The deployment fakes keep the real client's consent checks."""

from dataclasses import replace
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from tests.fakes.deploy import FaultyCloudClient, InMemoryDeploymentStateStore
from vibey.application.engine.models.deploy_step import DeployStep
from vibey.application.engine.models.mutation_not_authorized_error import MutationNotAuthorizedError
from vibey.domain.engine.models.cost_boundary import CostBoundary
from vibey.domain.engine.models.identity_authority import IdentityAuthority
from vibey.domain.engine.models.recovery_policy import RecoveryPolicy
from vibey.domain.engine.models.topology_config import TopologyConfig
from vibey.domain.engine.models.verification_contract import VerificationContract
from vibey.domain.engine.services.azure_target_scope import AzureTargetScope
from vibey.domain.engine.services.deployment_consent import DeploymentConsent
from vibey.domain.engine.services.deployment_spec import DeploymentSpec
from vibey.infrastructure.engine.services.azure_cli_adapter import AzureCliAdapter
from vibey.infrastructure.engine.services.in_memory_azure_client_adapter import (
    InMemoryAzureClientAdapter,
)

SPEC = DeploymentSpec(
    "spec-1",
    "1.0",
    AzureTargetScope("tenant-1", "sub-1", "rg-1", "dev", "eastus"),
    IdentityAuthority("workload_identity", "id-1", ("Contributor",)),
    TopologyConfig("container_app", "bicep", "Standard_B1s"),
    RecoveryPolicy("revision", True),
    VerificationContract("/health", ("curl /health",), 30),
    CostBoundary(100.0, 10.0),
)
CONSENT = DeploymentConsent(
    "c-1", SPEC.scope_digest(), "user", datetime(2026, 8, 15, tzinfo=UTC), True
)


async def test_cloud_records_steps_and_delegates() -> None:
    cloud = FaultyCloudClient()

    assert (await cloud.discover_environment(SPEC.target_scope)).subscription_id == "sub-1"
    assert (await cloud.execute_plan(SPEC, CONSENT)).deployment_id == "dep-spec-1"
    status = await cloud.get_resource_status(SPEC.target_scope, "spec-1")
    await cloud.delete_resource(SPEC.target_scope, "spec-1", CONSENT)

    assert status.health_state == "Healthy"
    assert cloud.steps_run == [DeployStep.DISCOVER, DeployStep.APPLY, DeployStep.VERIFY]


@pytest.mark.parametrize("step", [DeployStep.DISCOVER, DeployStep.APPLY, DeployStep.VERIFY])
async def test_cloud_fails_at_the_scripted_step(step: DeployStep) -> None:
    cloud = FaultyCloudClient(fail_at=step)

    with pytest.raises(RuntimeError, match=f"cloud failure at {step}"):
        await cloud.discover_environment(SPEC.target_scope)
        await cloud.execute_plan(SPEC, CONSENT)
        await cloud.get_resource_status(SPEC.target_scope, "spec-1")

    assert cloud.steps_run[-1] == step


async def test_cloud_raises_the_given_failure() -> None:
    cloud = FaultyCloudClient(fail_at=DeployStep.APPLY, failure=PermissionError("policy"))

    with pytest.raises(PermissionError, match="policy"):
        await cloud.execute_plan(SPEC, CONSENT)


async def test_cloud_keeps_real_consent_checks() -> None:
    refused = replace(CONSENT, explicit_mutation_authorized=False)

    with pytest.raises(MutationNotAuthorizedError, match="not authorized"):
        await FaultyCloudClient().execute_plan(SPEC, refused)
    with pytest.raises(MutationNotAuthorizedError, match="digest mismatch"):
        await FaultyCloudClient().delete_resource(
            SPEC.target_scope, "spec-1", replace(CONSENT, target_scope_digest="stale")
        )


async def test_cloud_can_degrade_at_verify() -> None:
    status = await FaultyCloudClient(degrade_at_verify=True).get_resource_status(
        SPEC.target_scope, "spec-1"
    )

    assert (status.provisioning_state, status.health_state) == ("Failed", "Degraded")


async def test_state_store_round_trips_spec_and_consent_per_project() -> None:
    store = InMemoryDeploymentStateStore()
    project, other = uuid4(), uuid4()

    await store.save_spec(project, SPEC)
    await store.save_consent(project, CONSENT)

    assert (store.load_spec(project), store.load_consent(project)) == (SPEC, CONSENT)
    assert (store.load_spec(other), store.load_consent(other)) == (None, None)
    assert (store.saved_specs, store.saved_consents) == ([SPEC], [CONSENT])


async def test_cloud_preview_records_the_plan_step_and_delegates() -> None:
    cloud = FaultyCloudClient()

    changes = await cloud.preview_plan(SPEC)

    assert cloud.steps_run == [DeployStep.PLAN]
    assert changes == await InMemoryAzureClientAdapter().preview_plan(SPEC)


async def test_cloud_preview_fails_at_plan_on_cue() -> None:
    cloud = FaultyCloudClient(fail_at=DeployStep.PLAN, failure=PermissionError("policy"))

    with pytest.raises(PermissionError, match="policy"):
        await cloud.preview_plan(SPEC)


async def test_cloud_preview_refuses_an_inner_client_that_cannot_preview() -> None:
    with pytest.raises(TypeError, match="cannot preview a plan"):
        await FaultyCloudClient(AzureCliAdapter()).preview_plan(SPEC)
