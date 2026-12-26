# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Concrete Azure adapters implementing AzureClientPort (Milestone 10 task 10.4)."""

from datetime import UTC, datetime
from typing import Any

from vibey.application.engine.models.azure_discovery_result import AzureDiscoveryResult
from vibey.application.engine.models.azure_execution_result import AzureExecutionResult
from vibey.application.engine.models.azure_resource_status import AzureResourceStatus
from vibey.application.engine.models.mutation_not_authorized_error import MutationNotAuthorizedError
from vibey.application.engine.services.interfaces.cloud_plan_preview_port_interface import (
    CloudPlanPreviewPortInterface,
)
from vibey.domain.engine.models.change_action import ChangeAction
from vibey.domain.engine.models.normalized_resource_change import NormalizedResourceChange
from vibey.domain.engine.services.azure_target_scope import AzureTargetScope
from vibey.domain.engine.services.deployment_consent import DeploymentConsent
from vibey.domain.engine.services.deployment_spec import DeploymentSpec
from vibey.infrastructure.engine.services.interfaces.in_memory_azure_client_adapter_interface import (
    InMemoryAzureClientAdapterInterface,
)


class InMemoryAzureClientAdapter(
    InMemoryAzureClientAdapterInterface, CloudPlanPreviewPortInterface
):
    """In-memory Azure client test double for deterministic testing."""

    def __init__(self) -> None:
        self.resources: dict[str, dict[str, Any]] = {}
        self.deployments: list[AzureExecutionResult] = []

    async def discover_environment(self, scope: AzureTargetScope) -> AzureDiscoveryResult:
        return AzureDiscoveryResult(
            tenant_id=scope.tenant_id,
            subscription_id=scope.subscription_id,
            resource_group=scope.resource_group,
            location=scope.region,
            existing_resources=tuple(
                {"resource_id": key, **value} for key, value in sorted(self.resources.items())
            ),
            policies=(),
        )

    async def execute_plan(
        self, spec: DeploymentSpec, consent: DeploymentConsent
    ) -> AzureExecutionResult:
        self._verify_consent(consent, spec.scope_digest())
        now = datetime.now(UTC)
        result = AzureExecutionResult(
            deployment_id=f"dep-{spec.spec_id}",
            provisioning_state="Succeeded",
            outputs={"endpoint": f"https://{spec.spec_id}.azurewebsites.net"},
            applied_at=now,
        )
        self.deployments.append(result)
        self.resources[spec.spec_id] = {
            "provisioning_state": "Succeeded",
            "health_state": "Healthy",
        }
        return result

    async def get_resource_status(
        self, scope: AzureTargetScope, resource_id: str
    ) -> AzureResourceStatus:
        res = self.resources.get(resource_id, {})
        return AzureResourceStatus(
            resource_id=resource_id,
            provisioning_state=res.get("provisioning_state", "Succeeded"),
            health_state=res.get("health_state", "Healthy"),
        )

    async def delete_resource(
        self, scope: AzureTargetScope, resource_id: str, consent: DeploymentConsent
    ) -> None:
        self._verify_consent(consent, scope.digest())
        self.resources.pop(resource_id, None)

    async def preview_plan(self, spec: DeploymentSpec) -> tuple[NormalizedResourceChange, ...]:
        """Read-only: what execute_plan would change. Never mutates; needs no consent."""
        action = ChangeAction.MODIFY if spec.spec_id in self.resources else ChangeAction.CREATE
        return (
            NormalizedResourceChange(
                resource_id=spec.spec_id, resource_type="vibey/deployment", action=action
            ),
        )

    def _verify_consent(self, consent: DeploymentConsent, expected_digest: str) -> None:
        if not consent.explicit_mutation_authorized:
            raise MutationNotAuthorizedError(
                "Mutation rejected: explicit mutation consent is not authorized."
            )
        if consent.target_scope_digest != expected_digest:
            raise MutationNotAuthorizedError(
                f"Mutation rejected: consent scope digest mismatch "
                f"(expected {expected_digest}, got {consent.target_scope_digest})."
            )
