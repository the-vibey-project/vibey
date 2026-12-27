# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from datetime import UTC, datetime

import pytest

from tests.fakes.deploy import FaultyCloudClient
from vibey.application.engine.models.deploy_step import DeployStep
from vibey.application.engine.models.mutation_not_authorized_error import MutationNotAuthorizedError
from vibey.application.engine.services.interfaces.cloud_client_port_interface import (
    CloudClientPortInterface,
)
from vibey.domain.engine.models.cost_boundary import CostBoundary
from vibey.domain.engine.models.identity_authority import IdentityAuthority
from vibey.domain.engine.models.recovery_policy import RecoveryPolicy
from vibey.domain.engine.models.topology_config import TopologyConfig
from vibey.domain.engine.models.verification_contract import VerificationContract
from vibey.domain.engine.services.azure_target_scope import AzureTargetScope
from vibey.domain.engine.services.deployment_consent import DeploymentConsent
from vibey.domain.engine.services.deployment_spec import DeploymentSpec

NOW = datetime(2026, 8, 15, tzinfo=UTC)


def _sample_spec() -> DeploymentSpec:
    target = AzureTargetScope("tenant-1", "sub-1", "rg-1", "dev", "eastus")
    identity = IdentityAuthority("workload_identity", "id-1", ("Contributor",))
    topology = TopologyConfig("container_app", "bicep", "Standard_B1s")
    recovery = RecoveryPolicy("revision", True)
    verification = VerificationContract("/health", ("curl /health",), 30)
    cost = CostBoundary(100.0, 10.0)
    return DeploymentSpec("spec-1", "1.0", target, identity, topology, recovery, verification, cost)


def test_azure_client_port_implements_protocol() -> None:
    client: CloudClientPortInterface = FaultyCloudClient()
    assert isinstance(client, CloudClientPortInterface)


@pytest.mark.asyncio
async def test_azure_client_port_discovery() -> None:
    client = FaultyCloudClient()
    spec = _sample_spec()
    discovery = await client.discover_environment(spec.target_scope)
    assert discovery.subscription_id == "sub-1"
    assert discovery.resource_group == "rg-1"


@pytest.mark.asyncio
async def test_azure_client_port_mutation_consent_enforcement() -> None:
    client = FaultyCloudClient()
    spec = _sample_spec()

    # Unauthorized consent raises error
    unauthorized_consent = DeploymentConsent(
        consent_id="c-1",
        target_scope_digest=spec.scope_digest(),
        granted_by="user",
        granted_at=NOW,
        explicit_mutation_authorized=False,
    )
    with pytest.raises(MutationNotAuthorizedError, match="not authorized"):
        await client.execute_plan(spec, unauthorized_consent)

    # Mismatched scope digest raises error
    mismatched_consent = DeploymentConsent(
        consent_id="c-2",
        target_scope_digest="wrong_digest",
        granted_by="user",
        granted_at=NOW,
        explicit_mutation_authorized=True,
    )
    with pytest.raises(MutationNotAuthorizedError, match="digest mismatch"):
        await client.execute_plan(spec, mismatched_consent)

    # Valid consent succeeds
    valid_consent = DeploymentConsent(
        consent_id="c-3",
        target_scope_digest=spec.scope_digest(),
        granted_by="user",
        granted_at=NOW,
        explicit_mutation_authorized=True,
    )
    result = await client.execute_plan(spec, valid_consent)
    assert result.deployment_id == "dep-spec-1"
    assert client.steps_run == [DeployStep.APPLY] * 3
