# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.models.azure_discovery_result import AzureDiscoveryResult
    from vibey.application.engine.models.azure_execution_result import AzureExecutionResult
    from vibey.application.engine.models.azure_resource_status import AzureResourceStatus


@runtime_checkable
class CloudClientPortInterface(Protocol):
    """Application port for cloud interactions with strict mutation authorization."""

    async def discover_environment(self, scope: Any) -> AzureDiscoveryResult:
        """Read-only discovery of subscription, resource group, and existing infrastructure."""
        ...

    async def execute_plan(self, spec: Any, consent: Any) -> AzureExecutionResult:
        """Executes deployment plan. Requires explicit mutation consent."""
        ...

    async def get_resource_status(self, scope: Any, resource_id: str) -> AzureResourceStatus:
        """Read-only resource provisioning and health status check."""
        ...

    async def delete_resource(self, scope: Any, resource_id: str, consent: Any) -> None:
        """Deletes specified resource. Requires explicit mutation consent."""
        ...
