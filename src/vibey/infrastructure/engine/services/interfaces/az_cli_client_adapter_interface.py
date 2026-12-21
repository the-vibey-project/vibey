# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `AzCliClientAdapter` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.models.azure_discovery_result import AzureDiscoveryResult
    from vibey.application.engine.models.azure_execution_result import AzureExecutionResult
    from vibey.application.engine.models.azure_resource_status import AzureResourceStatus
    from vibey.domain.engine.services.interfaces.azure_target_scope_interface import (
        AzureTargetScopeInterface,
    )
    from vibey.domain.engine.services.interfaces.deployment_consent_interface import (
        DeploymentConsentInterface,
    )
    from vibey.domain.engine.services.interfaces.deployment_spec_interface import (
        DeploymentSpecInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.command_executor_interface import (
        CommandExecutorInterface,
    )


@runtime_checkable
class AzCliClientAdapterInterface(Protocol):
    @property
    def executor(self) -> CommandExecutorInterface:
        """What every `az` call goes through."""
        ...

    async def discover_environment(
        self, scope: AzureTargetScopeInterface
    ) -> AzureDiscoveryResult: ...

    async def execute_plan(
        self, spec: DeploymentSpecInterface, consent: DeploymentConsentInterface
    ) -> AzureExecutionResult: ...

    async def get_resource_status(
        self, scope: AzureTargetScopeInterface, resource_id: str
    ) -> AzureResourceStatus: ...

    async def delete_resource(
        self,
        scope: AzureTargetScopeInterface,
        resource_id: str,
        consent: DeploymentConsentInterface,
    ) -> None: ...
