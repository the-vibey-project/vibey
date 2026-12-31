# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Leave DESIGN for BUILD with what the person has already said (`vibey design skip`)."""

from __future__ import annotations

from typing import cast
from uuid import UUID

from vibey.application.engine.contracts.design_skip_report import DesignSkipReport
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.services.interfaces.design_ledger_interface import (
    DesignLedgerInterface,
)
from vibey.application.engine.services.interfaces.design_skip_service_interface import (
    DesignSkipServiceInterface,
)
from vibey.application.engine.services.interfaces.design_skip_store_interface import (
    DesignSkipStoreInterface,
)
from vibey.application.engine.services.interfaces.design_spec_repository_interface import (
    DesignSpecRepositoryInterface,
)
from vibey.application.engine.services.interfaces.project_reader_interface import (
    ProjectReaderInterface,
)
from vibey.domain.engine.models.design_skip_refused import DesignSkipRefused
from vibey.domain.engine.models.direct_build import DirectBuild
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.unknown_project import UnknownProject
from vibey.domain.engine.services.design_spec import DesignSpec
from vibey.domain.engine.services.interfaces.design_spec_interface import (
    DesignSpecInterface,
)


class DesignSkipService(DesignSkipServiceInterface):
    INTAKE_SOURCE = "github-issue"
    """How `vibey new` marks the intake: DESIGN writes model text under the same event kind."""

    def __init__(
        self,
        *,
        projects: ProjectReaderInterface,
        ledger: DesignLedgerInterface,
        specs: DesignSpecRepositoryInterface,
        store: DesignSkipStoreInterface,
    ) -> None:
        self._projects = projects
        self._ledger = ledger
        self._specs = specs
        self._store = store

    async def project(self, project_id: UUID) -> ProjectRecord:
        project = await self._projects.get(project_id)
        if project is None:
            raise UnknownProject(f"unknown project {project_id}")
        if project.phase is not Phase.DESIGN:
            raise DesignSkipRefused(
                f"project {project_id} is in {project.phase.value}, not design: there is no "
                "DESIGN to skip"
            )
        return project

    async def task(self, project_id: UUID) -> str:
        events = await self._ledger.all_for_project(project_id)
        intake = [
            str(event.payload.get("text", "")).strip()
            for event in events
            if event.kind is EventKind.TRANSCRIPT_RECORDED
            and event.payload.get("source") == DesignSkipService.INTAKE_SOURCE
        ]
        said = "\n\n".join(text for text in intake if text)
        if not said:
            return ""
        asked = {
            str(event.payload.get("item_id")): str(event.payload.get("text", ""))
            for event in events
            if event.kind is EventKind.QUESTION_ASKED
        }
        answered = {
            str(event.payload.get("item_id")): str(event.payload.get("answer", ""))
            for event in events
            if event.kind is EventKind.ANSWER_GIVEN
        }
        decided = [f"- {asked[key]} {answer}" for key, answer in answered.items() if key in asked]
        if not decided:
            return said
        return said + "\n\nAlready decided:\n" + "\n".join(decided)

    async def preview(self, project_id: UUID) -> DesignSkipReport:
        return await self._store.preview(project_id)

    async def skip(
        self,
        project: ProjectRecord,
        *,
        spec: DesignSpecInterface,
        direct: DirectBuild,
        by: str,
    ) -> ProjectRecord:
        if (report := await self._store.preview(project.project_id)).running_jobs:
            raise DesignSkipRefused(self._running(project.project_id, report.running_jobs))
        said = cast(DesignSpec, spec)  # the interface layer cannot name the service
        await self._specs.save(project.project_id, project.cycle, said)
        await self._specs.publish(project.project_id, project.cycle, said)
        return await self._store.skip(
            project.project_id, direct=direct, criteria=len(said.criteria), by=by
        )

    @staticmethod
    def _running(project_id: UUID, count: int) -> str:
        return (
            f"{count} DESIGN job is running: stop it first with "
            f"`vibey recover --project {project_id} --stop-workers`"
        )
