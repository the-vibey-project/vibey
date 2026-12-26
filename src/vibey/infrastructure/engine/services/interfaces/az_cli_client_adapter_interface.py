# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `AzCliClientAdapter` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.cloud_plan_preview_port_interface import (
    CloudPlanPreviewPortInterface,
)

if TYPE_CHECKING:
    from vibey.application.engine.models.azure_discovery_result import AzureDiscoveryResult
    from vibey.application.engine.models.azure_execution_result import AzureExecutionResult
    from vibey.application.engine.models.azure_resource_status import AzureResourceStatus
    from vibey.infrastructure.engine.services.interfaces.command_executor_interface import (
        CommandExecutorInterface,
    )


@runtime_checkable
class AzCliClientAdapterInterface(CloudPlanPreviewPortInterface, Protocol):
    @property
    def executor(self) -> CommandExecutorInterface:
        """What every `az` call goes through."""
        ...

    async def preflight(self) -> bool:
        """Whether `az` is installed and logged in."""
        ...

    async def discover_environment(self, scope: Any) -> AzureDiscoveryResult: ...

    async def execute_plan(self, spec: Any, consent: Any) -> AzureExecutionResult: ...

    async def get_resource_status(self, scope: Any, resource_id: str) -> AzureResourceStatus: ...

    async def delete_resource(self, scope: Any, resource_id: str, consent: Any) -> None: ...
