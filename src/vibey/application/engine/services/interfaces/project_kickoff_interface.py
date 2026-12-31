# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ProjectKickoff` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.project_record import ProjectRecord
    from vibey.application.engine.services.interfaces.design_acceptor_interface import (
        DesignAcceptorInterface,
    )
    from vibey.application.engine.services.interfaces.design_spec_repository_interface import (
        DesignSpecRepositoryInterface,
    )
    from vibey.application.engine.services.interfaces.job_repository_interface import (
        JobRepositoryInterface,
    )
    from vibey.application.engine.services.interfaces.project_store_interface import (
        ProjectStoreInterface,
    )
    from vibey.application.engine.services.interfaces.queue_priority_service_interface import (
        QueuePriorityServiceInterface,
    )
    from vibey.domain.engine.models.direct_build import DirectBuild
    from vibey.domain.engine.services.design_spec import DesignSpec


@runtime_checkable
class ProjectKickoffInterface(Protocol):
    @staticmethod
    async def enqueue_design_interview(
        *,
        projects: ProjectStoreInterface,
        jobs: JobRepositoryInterface,
        project_id: UUID,
        origin: str = ...,
        priority: QueuePriorityServiceInterface | None = ...,
    ) -> UUID:
        """Move a fresh project into DESIGN and enqueue its interview."""
        ...

    @staticmethod
    async def accept_supplied_design(
        *,
        projects: ProjectStoreInterface,
        specs: DesignSpecRepositoryInterface,
        acceptor: DesignAcceptorInterface,
        project_id: UUID,
        spec: Any,
        accepted_by: str = ...,
        direct: DirectBuild | None = ...,
    ) -> ProjectRecord:
        """Skip DESIGN: this reviewed spec is the design, so there is nothing to interview."""
        ...

    @staticmethod
    async def start_in_review(
        *,
        projects: ProjectStoreInterface,
        specs: DesignSpecRepositoryInterface,
        jobs: JobRepositoryInterface,
        project_id: UUID,
        spec: DesignSpec,
        run_commands: Sequence[str],
    ) -> ProjectRecord: ...
