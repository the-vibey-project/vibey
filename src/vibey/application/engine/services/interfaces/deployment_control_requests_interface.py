# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DeploymentControlRequests` offers; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.deployment_control_request import (
        DeploymentControlRequest,
    )


@runtime_checkable
class DeploymentControlRequestsInterface(Protocol):
    async def request_plan(self, project_id: UUID) -> DeploymentControlRequest: ...

    async def request_cancel(self, project_id: UUID) -> DeploymentControlRequest: ...

    async def request_rollback(self, project_id: UUID) -> DeploymentControlRequest: ...

    async def latest_plan(self, project_id: UUID, job_id: UUID) -> Mapping[str, object] | None: ...
