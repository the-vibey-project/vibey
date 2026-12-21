# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `FileDeploymentStateRepository` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.deployment_consent_interface import (
        DeploymentConsentInterface,
    )
    from vibey.domain.engine.services.interfaces.deployment_spec_interface import (
        DeploymentSpecInterface,
    )


@runtime_checkable
class FileDeploymentStateRepositoryInterface(Protocol):
    @property
    def spec_path(self) -> Path: ...

    @property
    def consent_path(self) -> Path: ...

    async def save_spec(self, project_id: UUID, spec: DeploymentSpecInterface) -> None: ...

    async def save_consent(self, project_id: UUID, consent: DeploymentConsentInterface) -> None: ...

    def load_spec(self, project_id: UUID) -> DeploymentSpecInterface | None: ...

    def load_consent(self, project_id: UUID) -> DeploymentConsentInterface | None: ...
