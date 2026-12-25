# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The append every operations fake makes for one project, as its PostgreSQL adapter would."""

from collections.abc import Mapping
from datetime import datetime
from uuid import UUID

from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.projects import InMemoryProjectRepository
from tests.fakes.system import FakeClock
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.unknown_project import UnknownProject
from vibey.domain.engine.models.wrong_phase import WrongPhase
from vibey.domain.engine.services.correlation import Correlation
from vibey.domain.engine.services.ledger import Ledger
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft


class ProjectEvents:
    """The project table and the ledger the operations fakes share."""

    def __init__(
        self,
        projects: InMemoryProjectRepository,
        ledger: InMemoryLedgerRepository,
        clock: FakeClock,
    ) -> None:
        self.projects = projects
        self.ledger = ledger
        self.clock = clock

    async def require(self, project_id: UUID) -> ProjectRecord:
        project = await self.projects.get(project_id)
        if project is None:
            raise UnknownProject(f"unknown project {project_id}")
        return project

    async def append(
        self,
        project: ProjectRecord,
        kind: EventKind,
        payload: Mapping[str, object],
        at: datetime,
        *,
        engine_id: EngineId | None = None,
        job_id: UUID | None = None,
    ) -> None:
        if not isinstance(project.phase, Phase):
            raise WrongPhase(f"project {project.project_id} is in a phase this vibey does not know")
        body = dict(payload)
        await self.ledger.append(
            LedgerEventDraft(
                project_id=project.project_id,
                cycle=project.cycle,
                phase=project.phase,
                kind=kind,
                engine_id=engine_id,
                job_id=job_id,
                causation_id=None,
                correlation_id=Correlation.delivery_correlation()
                .for_project(project.project_id)
                .value,
                provenance=Provenance.TRUSTED,
                produced_at=at,
                payload=body,
                digest=Ledger.digest_event(body),
            )
        )
