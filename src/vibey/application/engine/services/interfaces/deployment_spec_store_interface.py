# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    pass


@runtime_checkable
class DeploymentSpecStoreInterface(Protocol):
    """Persists the synthesized DeploymentSpec so the execute/review stages'
    spec_provider callables have something real to read."""

    async def save_spec(self, project_id: UUID, spec: Any) -> None: ...
