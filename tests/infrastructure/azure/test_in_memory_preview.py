# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The cloud protocol's read-only preview verb, over the in-memory client (#506)."""

from dataclasses import replace
from datetime import UTC, datetime

import pytest

from vibey.application.engine.services.interfaces.cloud_client_port_interface import (
    CloudClientPortInterface,
)
from vibey.application.engine.services.interfaces.cloud_plan_preview_port_interface import (
    CloudPlanPreviewPortInterface,
)
from vibey.domain.engine.models.change_action import ChangeAction
from vibey.domain.engine.models.cost_boundary import CostBoundary
from vibey.domain.engine.models.identity_authority import IdentityAuthority
from vibey.domain.engine.models.normalized_resource_change import NormalizedResourceChange
from vibey.domain.engine.models.recovery_policy import RecoveryPolicy
from vibey.domain.engine.models.topology_config import TopologyConfig
from vibey.domain.engine.models.verification_contract import VerificationContract
from vibey.domain.engine.services.azure_target_scope import AzureTargetScope
from vibey.domain.engine.services.deployment_consent import DeploymentConsent
from vibey.domain.engine.services.deployment_spec import DeploymentSpec
from vibey.infrastructure.engine.services.azure_cli_adapter import AzureCliAdapter
from vibey.infrastructure.engine.services.in_memory_aws_client_adapter import (
    InMemoryAWSClientAdapter,
)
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


@pytest.mark.asyncio
async def test_a_first_deploy_previews_one_create() -> None:
    changes = await InMemoryAzureClientAdapter().preview_plan(SPEC)

    assert changes == (NormalizedResourceChange("spec-1", "vibey/deployment", ChangeAction.CREATE),)


@pytest.mark.asyncio
async def test_a_redeploy_previews_a_modify() -> None:
    adapter = InMemoryAzureClientAdapter()
    await adapter.execute_plan(SPEC, CONSENT)

    (change,) = await adapter.preview_plan(SPEC)

    assert change.action is ChangeAction.MODIFY


@pytest.mark.asyncio
async def test_preview_never_mutates_and_needs_no_consent() -> None:
    adapter = InMemoryAzureClientAdapter()

    await adapter.preview_plan(SPEC)
    await adapter.preview_plan(SPEC)

    assert adapter.resources == {}
    assert adapter.deployments == []


@pytest.mark.asyncio
async def test_discovery_reports_what_the_in_memory_cloud_holds() -> None:
    adapter = InMemoryAzureClientAdapter()
    assert (await adapter.discover_environment(SPEC.target_scope)).existing_resources == ()
    later = replace(SPEC, spec_id="spec-0")
    later_consent = replace(CONSENT, target_scope_digest=later.scope_digest())
    await adapter.execute_plan(SPEC, CONSENT)
    await adapter.execute_plan(later, later_consent)

    held = (await adapter.discover_environment(SPEC.target_scope)).existing_resources

    healthy = {"provisioning_state": "Succeeded", "health_state": "Healthy"}
    assert held == ({"resource_id": "spec-0", **healthy}, {"resource_id": "spec-1", **healthy})
    consent = replace(CONSENT, target_scope_digest=SPEC.target_scope.digest())
    await adapter.delete_resource(SPEC.target_scope, "spec-1", consent)
    await adapter.delete_resource(SPEC.target_scope, "spec-0", consent)
    assert (await adapter.discover_environment(SPEC.target_scope)).existing_resources == ()


def test_the_in_memory_client_speaks_both_protocols() -> None:
    adapter = InMemoryAzureClientAdapter()

    assert isinstance(adapter, CloudClientPortInterface)
    assert isinstance(adapter, CloudPlanPreviewPortInterface)


def test_a_client_without_the_verb_cannot_preview() -> None:
    assert isinstance(AzureCliAdapter(), CloudClientPortInterface)
    assert not isinstance(AzureCliAdapter(), CloudPlanPreviewPortInterface)
    assert not isinstance(InMemoryAWSClientAdapter(), CloudPlanPreviewPortInterface)
