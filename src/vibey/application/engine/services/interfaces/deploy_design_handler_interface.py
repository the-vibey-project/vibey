# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DeployDesignHandler` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.deploy_config import DeployConfig
    from vibey.domain.engine.services.interfaces.deployment_spec_interface import (
        DeploymentSpecInterface,
    )


@runtime_checkable
class DeployDesignHandlerInterface(Protocol):
    @staticmethod
    def build_deployment_spec(
        *,
        project_id: UUID,
        cycle: int,
        answers: Mapping[str, object],
        deploy: DeployConfig | None = None,
    ) -> DeploymentSpecInterface:
        """Synthesizes the DeploymentSpec from the elicitation answers."""
        ...
