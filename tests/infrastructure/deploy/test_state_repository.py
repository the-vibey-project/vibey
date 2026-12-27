# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""FileDeploymentStateRepository: spec/consent round-trips and the
consent-is-never-silently-reused digest invariant."""

import hashlib
import json
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from vibey.domain.engine.models.cost_boundary import CostBoundary
from vibey.domain.engine.models.identity_authority import IdentityAuthority
from vibey.domain.engine.models.recovery_policy import RecoveryPolicy
from vibey.domain.engine.models.topology_config import TopologyConfig
from vibey.domain.engine.models.verification_contract import VerificationContract
from vibey.domain.engine.services.azure_target_scope import AzureTargetScope
from vibey.domain.engine.services.deployment_consent import DeploymentConsent
from vibey.domain.engine.services.deployment_spec import DeploymentSpec
from vibey.infrastructure.engine.repositories.file_deployment_state_repository import (
    FileDeploymentStateRepository,
)


def _spec(resource_group: str = "rg-one") -> DeploymentSpec:
    return DeploymentSpec(
        spec_id="dep-abc",
        version="1",
        target_scope=AzureTargetScope(
            tenant_id="t-1",
            subscription_id="s-1",
            resource_group=resource_group,
            environment="dev",
            region="eastus",
            tags={"team": "vibey"},
        ),
        identity=IdentityAuthority(
            identity_type="managed_identity",
            principal_id="p-1",
            approved_roles=("Contributor",),
        ),
        topology=TopologyConfig(
            service_type="container_app", iac_provider="bicep", sku="consumption"
        ),
        recovery_policy=RecoveryPolicy(progressive_exposure="canary"),
        verification=VerificationContract(smoke_tests=("curl /health",)),
        cost_boundary=CostBoundary(max_monthly_budget_usd=100.0, max_deployment_cost_usd=10.0),
        secret_references=("kv:app-secret",),
    )


async def test_spec_round_trips(tmp_path: Path) -> None:
    repo = FileDeploymentStateRepository(tmp_path)
    project_id = uuid4()

    assert repo.load_spec(project_id) is None
    await repo.save_spec(project_id, _spec())

    loaded = repo.load_spec(project_id)
    assert loaded == _spec()
    assert loaded is not None
    assert loaded.validate() == []


async def test_consent_round_trips(tmp_path: Path) -> None:
    repo = FileDeploymentStateRepository(tmp_path)
    project_id = uuid4()
    consent = DeploymentConsent(
        consent_id="c-1",
        target_scope_digest=_spec().scope_digest(),
        granted_by="user",
        granted_at=datetime(2026, 8, 19, 12, 0, tzinfo=UTC),
    )

    assert repo.load_consent(project_id) is None
    await repo.save_consent(project_id, consent)

    loaded = repo.load_consent(project_id)
    assert loaded == consent


async def test_consent_never_silently_reused_after_a_spec_change(tmp_path: Path) -> None:
    """A design loop-back that changes the deployment scope produces a new
    digest -- the persisted consent stops matching and execute must refuse
    until the human re-accepts."""
    repo = FileDeploymentStateRepository(tmp_path)
    project_id = uuid4()
    original = _spec()
    await repo.save_spec(project_id, original)
    consent = DeploymentConsent(
        consent_id="c-1",
        target_scope_digest=original.scope_digest(),
        granted_by="user",
        granted_at=datetime(2026, 8, 19, 12, 0, tzinfo=UTC),
    )
    await repo.save_consent(project_id, consent)
    loaded_consent = repo.load_consent(project_id)
    assert loaded_consent is not None
    assert loaded_consent.matches_spec(original) is True

    changed = _spec(resource_group="rg-two")
    await repo.save_spec(project_id, changed)

    reloaded_spec = repo.load_spec(project_id)
    assert reloaded_spec is not None
    assert loaded_consent.matches_spec(reloaded_spec) is False


async def test_the_provider_round_trips(tmp_path: Path) -> None:
    repo = FileDeploymentStateRepository(tmp_path)
    azure = replace(_spec(), target_scope=replace(_spec().target_scope, provider="azure"))

    await repo.save_spec(uuid4(), azure)

    assert repo.load_spec(uuid4()) == azure


async def test_a_spec_written_before_the_provider_field_loads_as_azure(tmp_path: Path) -> None:
    repo = FileDeploymentStateRepository(tmp_path)
    await repo.save_spec(uuid4(), _spec())
    raw = json.loads(repo.spec_path.read_text())
    del raw["target_scope"]["provider"]
    repo.spec_path.write_text(json.dumps(raw))

    loaded = repo.load_spec(uuid4())

    assert loaded is not None
    assert loaded.target_scope.provider == "azure"
    consent = DeploymentConsent(
        consent_id="c-legacy",
        target_scope_digest=hashlib.sha256(b"t-1:s-1:rg-one:dev").hexdigest(),
        granted_by="user",
        granted_at=datetime(2026, 8, 19, 12, 0, tzinfo=UTC),
    )
    assert consent.matches_spec(loaded) is True
