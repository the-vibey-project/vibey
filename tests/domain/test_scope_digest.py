# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""An Azure consent recorded before the provider joined the digest must still match."""

from __future__ import annotations

import hashlib
from dataclasses import replace
from datetime import UTC, datetime

import pytest

from vibey.domain.engine.models.cost_boundary import CostBoundary
from vibey.domain.engine.models.identity_authority import IdentityAuthority
from vibey.domain.engine.models.recovery_policy import RecoveryPolicy
from vibey.domain.engine.models.topology_config import TopologyConfig
from vibey.domain.engine.models.verification_contract import VerificationContract
from vibey.domain.engine.services.azure_target_scope import AzureTargetScope
from vibey.domain.engine.services.deployment_consent import DeploymentConsent
from vibey.domain.engine.services.deployment_spec import DeploymentSpec

PRE_PROVIDER = b"tenant-123:sub-456:rg-vibey-dev:dev"
AZURE_DIGEST = "a3aca17c2ecbacc58a642eebf46c8698516c80b467e177e1bd5afa8c9cb94fe9"
OPENSTACK_DIGEST = "57d727a9ffb8ec9eb505422ed834872e36ca66ee3072d0c8e110b69b66b66cb9"


def _scope(provider: str) -> AzureTargetScope:
    return AzureTargetScope(
        tenant_id="tenant-123",
        subscription_id="sub-456",
        resource_group="rg-vibey-dev",
        environment="dev",
        region="eastus",
        provider=provider,
    )


def _spec(scope: AzureTargetScope) -> DeploymentSpec:
    return DeploymentSpec(
        spec_id="spec-dep-1",
        version="1.0.0",
        target_scope=scope,
        identity=IdentityAuthority("workload_identity_oidc", "principal-789", ("Contributor",)),
        topology=TopologyConfig("container_app", "bicep", "Standard_B1s"),
        recovery_policy=RecoveryPolicy("revision", True),
        verification=VerificationContract("/health", (), 60),
        cost_boundary=CostBoundary(100.0, 10.0),
    )


def test_the_legacy_provider_is_azure() -> None:
    assert AzureTargetScope.LEGACY_DIGEST_PROVIDER == "azure"


def test_an_azure_scope_keeps_its_pre_provider_digest() -> None:
    assert _scope("azure").digest() == AZURE_DIGEST
    assert _scope("azure").digest() == hashlib.sha256(PRE_PROVIDER).hexdigest()


def test_an_openstack_scope_hashes_the_provider_first_form() -> None:
    assert _scope("openstack").digest() == OPENSTACK_DIGEST
    assert hashlib.sha256(b"openstack:" + PRE_PROVIDER).hexdigest() == OPENSTACK_DIGEST


def test_every_provider_has_its_own_digest() -> None:
    assert len({_scope(p).digest() for p in ("azure", "openstack", "aws")}) == 3


def test_a_legacy_consent_matches_the_azure_spec_only() -> None:
    consent = DeploymentConsent(
        "c-legacy",
        hashlib.sha256(PRE_PROVIDER).hexdigest(),
        "operator",
        datetime(2026, 8, 15, tzinfo=UTC),
        True,
    )

    assert consent.matches_spec(_spec(_scope("azure"))) is True
    assert consent.matches_spec(_spec(_scope("openstack"))) is False


@pytest.mark.parametrize("provider", ["azure", "openstack"])
def test_valid_scopes_pass_validation(provider: str) -> None:
    assert _spec(_scope(provider)).validate() == []


@pytest.mark.parametrize("provider", ["", "   "])
def test_a_blank_provider_is_refused(provider: str) -> None:
    assert "provider is required" in _spec(_scope(provider)).validate()


@pytest.mark.parametrize(
    "name", ["provider", "tenant_id", "subscription_id", "resource_group", "environment"]
)
def test_a_colon_is_refused_in_every_digested_field(name: str) -> None:
    spec = _spec(replace(_scope("azure"), **{name: "a:b"}))

    assert f"{name} must not contain ':'" in spec.validate()
    assert spec.is_valid() is False
