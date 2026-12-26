# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `OpenStackCliAdapter` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.cloud_client_port_interface import (
    CloudClientPortInterface,
)
from vibey.application.engine.services.interfaces.cloud_plan_preview_port_interface import (
    CloudPlanPreviewPortInterface,
)


@runtime_checkable
class OpenStackCliAdapterInterface(
    CloudClientPortInterface, CloudPlanPreviewPortInterface, Protocol
):
    """The self-hosted OpenStack implementation of the cloud port, over the `openstack` CLI."""

    async def preflight(self) -> bool:
        """Whether `openstack token issue` succeeds through the injected executor."""
        ...

    @staticmethod
    def stack_state(stack_status: str) -> str:
        """A Heat stack status as a provisioning state."""
        ...
