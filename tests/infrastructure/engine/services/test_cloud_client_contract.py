# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One consent contract for every `CloudClientPortInterface` adapter (#85, #1512).

The port says a mutation requires explicit consent bound to the scope it changes. Every test
double of a cloud runs the same assertions, so none can accept what another refuses.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime

import pytest

from vibey.application.engine.models.mutation_not_authorized_error import (
    MutationNotAuthorizedError,
)
from vibey.application.engine.services.interfaces.cloud_client_port_interface import (
    CloudClientPortInterface,
)
from vibey.domain.engine.models.cost_boundary import CostBoundary
from vibey.domain.engine.models.deploy_config import DeployConfig
from vibey.domain.engine.models.identity_authority import IdentityAuthority
from vibey.domain.engine.models.recovery_policy import RecoveryPolicy
from vibey.domain.engine.models.topology_config import TopologyConfig
from vibey.domain.engine.models.unknown_cloud_target import UnknownCloudTarget
from vibey.domain.engine.models.verification_contract import VerificationContract
from vibey.domain.engine.services.azure_target_scope import AzureTargetScope
from vibey.domain.engine.services.deployment_consent import DeploymentConsent
from vibey.domain.engine.services.deployment_spec import DeploymentSpec
from vibey.infrastructure.engine.services.azure_cli_adapter import AzureCliAdapter
from vibey.infrastructure.engine.services.cloud_client_selector import CloudClientSelector
from vibey.infrastructure.engine.services.in_memory_aws_client_adapter import (
    InMemoryAWSClientAdapter,
)
from vibey.infrastructure.engine.services.in_memory_azure_client_adapter import (
    InMemoryAzureClientAdapter,
)

ADAPTERS = (InMemoryAWSClientAdapter, InMemoryAzureClientAdapter, AzureCliAdapter)
NOW = datetime(2026, 12, 27, tzinfo=UTC)
SCOPE = AzureTargetScope("tenant", "sub", "rg", "dev", "us-east-1", provider="aws")
SPEC = DeploymentSpec(
    "spec-1",
    "1.0",
    SCOPE,
    IdentityAuthority("user", "id-1"),
    TopologyConfig("container_app", "bicep", "Standard_B1s"),
    RecoveryPolicy("revision", True),
    VerificationContract(),
    CostBoundary(10.0, 5.0),
)


def _consent(digest: str, *, authorized: bool = True) -> DeploymentConsent:
    return DeploymentConsent("c-1", digest, "tester", NOW, authorized)


REFUSED = (
    pytest.param(_consent(SCOPE.digest(), authorized=False), "not authorized", id="unauthorized"),
    pytest.param(_consent("another-digest"), "digest mismatch", id="other-digest"),
    pytest.param(
        _consent(replace(SCOPE, provider="openstack").digest()),
        "digest mismatch",
        id="other-cloud",
    ),
)


@pytest.fixture(params=ADAPTERS, ids=lambda adapter: adapter.__name__)
def adapter(request: pytest.FixtureRequest) -> CloudClientPortInterface:
    built: CloudClientPortInterface = request.param()
    return built


def test_it_implements_the_port(adapter: CloudClientPortInterface) -> None:
    assert isinstance(adapter, CloudClientPortInterface)


async def test_discovery_answers_for_the_scope(adapter: CloudClientPortInterface) -> None:
    found = await adapter.discover_environment(SCOPE)

    assert (found.subscription_id, found.resource_group, found.location) == (
        "sub",
        "rg",
        "us-east-1",
    )


@pytest.mark.parametrize(("consent", "reason"), REFUSED)
async def test_execute_is_refused_without_consent_for_the_scope(
    adapter: CloudClientPortInterface, consent: DeploymentConsent, reason: str
) -> None:
    with pytest.raises(MutationNotAuthorizedError, match=reason):
        await adapter.execute_plan(SPEC, consent)

    assert (await adapter.discover_environment(SCOPE)).existing_resources == ()


@pytest.mark.parametrize(("consent", "reason"), REFUSED)
async def test_delete_is_refused_without_consent_for_the_scope(
    adapter: CloudClientPortInterface, consent: DeploymentConsent, reason: str
) -> None:
    with pytest.raises(MutationNotAuthorizedError, match=reason):
        await adapter.delete_resource(SCOPE, "spec-1", consent)


async def test_consented_mutations_run_and_a_repeat_delete_is_quiet(
    adapter: CloudClientPortInterface,
) -> None:
    consent = _consent(SCOPE.digest())

    result = await adapter.execute_plan(SPEC, consent)
    status = await adapter.get_resource_status(SCOPE, "spec-1")

    assert (result.provisioning_state, status.provisioning_state) == ("Succeeded", "Succeeded")
    await adapter.delete_resource(SCOPE, "spec-1", consent)
    await adapter.delete_resource(SCOPE, "spec-1", consent)


async def test_a_refused_delete_keeps_the_aws_resource() -> None:
    aws = InMemoryAWSClientAdapter()
    await aws.execute_plan(SPEC, _consent(SCOPE.digest()))

    with pytest.raises(MutationNotAuthorizedError):
        await aws.delete_resource(SCOPE, "spec-1", _consent("another-digest"))

    assert list(aws.resources) == ["spec-1"]


def test_aws_cannot_be_selected_and_openstack_stays_the_default() -> None:
    assert DeployConfig().target == "openstack"
    with pytest.raises(UnknownCloudTarget):
        CloudClientSelector().login_hint("aws")
