# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The declared-only AWS stand-in for the cloud port (#85).

It makes no AWS call and `CloudClientSelector` cannot select it: OpenStack stays the default
(sub-doctrine 8.b). It refuses a mutation without scope-bound consent, as every adapter must.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from vibey.application.engine.models.azure_discovery_result import AzureDiscoveryResult
from vibey.application.engine.models.azure_execution_result import AzureExecutionResult
from vibey.application.engine.models.azure_resource_status import AzureResourceStatus
from vibey.application.engine.services.interfaces.cloud_client_port_interface import (
    CloudClientPortInterface,
)
from vibey.domain.engine.services.azure_target_scope import AzureTargetScope
from vibey.domain.engine.services.deployment_consent import DeploymentConsent
from vibey.domain.engine.services.deployment_spec import DeploymentSpec
from vibey.infrastructure.engine.services.consent_guard import ConsentGuard
from vibey.infrastructure.engine.services.interfaces.in_memory_aws_client_adapter_interface import (
    InMemoryAwsClientAdapterInterface,
)


class InMemoryAWSClientAdapter(InMemoryAwsClientAdapterInterface):
    """A deterministic test double that implements CloudClientPort.

    The AWS adapter is *declared-only*: it never mutates real resources.
    The public contract matches AzureAdapter for compatibility.
    """

    def __init__(self) -> None:
        self.resources: dict[str, dict[str, Any]] = {}
        self.deployments: list[AzureExecutionResult] = []

    async def discover_environment(self, scope: AzureTargetScope) -> AzureDiscoveryResult:
        # Simple static response reflecting the scope provider.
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
        # Declared-only: record in memory, mutate nothing.
        now = datetime.now(UTC)
        result = AzureExecutionResult(
            deployment_id=f"aws-dep-{spec.spec_id}",
            provisioning_state="Succeeded",
            outputs={"endpoint": f"https://{spec.spec_id}.amazonaws.com"},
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
        ConsentGuard().require(consent, scope.digest())
        self.resources.pop(resource_id, None)

    AWSClientPort = CloudClientPortInterface
