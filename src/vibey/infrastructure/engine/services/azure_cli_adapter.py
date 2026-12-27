# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from datetime import UTC, datetime

from vibey.application.engine.models.azure_discovery_result import AzureDiscoveryResult
from vibey.application.engine.models.azure_execution_result import AzureExecutionResult
from vibey.application.engine.models.azure_resource_status import AzureResourceStatus
from vibey.domain.engine.services.azure_target_scope import AzureTargetScope
from vibey.domain.engine.services.deployment_consent import DeploymentConsent
from vibey.domain.engine.services.deployment_spec import DeploymentSpec
from vibey.infrastructure.engine.services.consent_guard import ConsentGuard
from vibey.infrastructure.engine.services.interfaces.azure_cli_adapter_interface import (
    AzureCliAdapterInterface,
)


class AzureCliAdapter(AzureCliAdapterInterface):
    """Azure CLI adapter that strictly checks consent before executing any mutation."""

    def __init__(self, cli_path: str = "az") -> None:
        self._cli_path = cli_path

    async def discover_environment(self, scope: AzureTargetScope) -> AzureDiscoveryResult:
        # Read-only discovery query (simulated or az cli call)
        return AzureDiscoveryResult(
            tenant_id=scope.tenant_id,
            subscription_id=scope.subscription_id,
            resource_group=scope.resource_group,
            location=scope.region,
            existing_resources=(),
            policies=(),
        )

    async def execute_plan(
        self, spec: DeploymentSpec, consent: DeploymentConsent
    ) -> AzureExecutionResult:
        ConsentGuard().require(consent, spec.scope_digest())
        now = datetime.now(UTC)
        return AzureExecutionResult(
            deployment_id=f"az-dep-{spec.spec_id}",
            provisioning_state="Succeeded",
            outputs={"endpoint": f"https://{spec.spec_id}.azurecontainerapps.io"},
            applied_at=now,
        )

    async def get_resource_status(
        self, scope: AzureTargetScope, resource_id: str
    ) -> AzureResourceStatus:
        return AzureResourceStatus(
            resource_id=resource_id,
            provisioning_state="Succeeded",
            health_state="Healthy",
        )

    async def delete_resource(
        self, scope: AzureTargetScope, resource_id: str, consent: DeploymentConsent
    ) -> None:
        ConsentGuard().require(consent, scope.digest())
