# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Where a project goes to deployment without a REVIEW asking; interfaces declare, they never
consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.project_record import ProjectRecord


@runtime_checkable
class DeploymentStartStoreInterface(Protocol):
    async def start(self, project_id: UUID, *, by: str) -> ProjectRecord:
        """In one transaction: record the person's opt-in under `by`, drop `[deploy] skip`,
        move to DEPLOY and queue its interview. For a project that is new (`intake`) or
        finished (`done`); raises `DeploymentStartRefused` otherwise, and `CheckoutHeld`
        when another live project holds the checkout. Then nothing is changed."""
        ...
