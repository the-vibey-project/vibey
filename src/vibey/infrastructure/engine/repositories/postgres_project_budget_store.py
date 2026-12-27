# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import ARRAY, Text, func, literal, select, update
from sqlalchemy.dialects.postgresql import JSONB

from vibey.application.engine.contracts.cap_change_outcome import CapChangeOutcome
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.services.ledger_budget_source import LedgerBudgetSource
from vibey.domain.engine.contracts.cap_request import CapRequest
from vibey.domain.engine.models.unknown_project import UnknownProject
from vibey.domain.engine.services.budget_caps import BudgetCaps
from vibey.domain.engine.services.cycle_caps import CycleCaps
from vibey.domain.engine.services.interfaces.cap_change_planner_interface import (
    CapChangePlannerInterface,
)
from vibey.infrastructure.engine.models.project_row_mapper import (
    ProjectRowMapper,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_project_budget_store_interface import (
    PostgresProjectBudgetStoreInterface,
)
from vibey.infrastructure.engine.repositories.ledger_repository import LedgerRepository
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables
from vibey.infrastructure.engine.repositories.project_budget_store_support import (
    ProjectBudgetStoreSupport,
)
from vibey.infrastructure.engine.repositories.project_repository import ProjectRepository
from vibey.infrastructure.engine.services.interfaces.budget_cap_draft_builder_interface import (
    BudgetCapDraftBuilderInterface,
)
from vibey.infrastructure.engine.services.interfaces.event_appender_interface import (
    EventAppenderInterface,
)

type CapsParser = Callable[[Mapping[str, object]], tuple[float | None, int | None]]


class PostgresProjectBudgetStore(PostgresProjectBudgetStoreInterface):
    """Changes a project's caps atomically with their ledger record. Built only inside
    `bootstrap.build_app`, and handed only to the budget service."""

    def __init__(
        self,
        orm: PostgresOrmInterface,
        *,
        planner: CapChangePlannerInterface = BudgetCaps.cap_change_planner(),
        caps: CapsParser = LedgerBudgetSource.caps_from_config,
        drafts: BudgetCapDraftBuilderInterface | None = None,
        appender: EventAppenderInterface = LedgerRepository.default_event_appender(),
        rows: ProjectRowMapper = ProjectRepository.project_rows(),
    ) -> None:
        if drafts is None:
            drafts = ProjectBudgetStoreSupport.budget_cap_drafts()
        self._orm = orm
        self._projects = OrmTables().table("project")
        self._planner = planner
        self._caps = caps
        self._drafts = drafts
        self._appender = appender
        self._rows = rows

    async def apply(
        self,
        project_id: UUID,
        request: CapRequest,
        *,
        by: str,
        account: str,
        at: datetime,
    ) -> CapChangeOutcome:
        projects = self._projects
        async with self._orm.transaction() as conn:
            # FOR NO KEY UPDATE: never blocks the KEY SHARE an event or a job takes.
            locked = (
                select(projects)
                .where(projects.c["id"] == project_id)
                .with_for_update(key_share=True)
            )
            project = self._project(project_id, (await conn.execute(locked)).mappings().first())
            max_dollars, max_turns = self._caps(project.config)
            changes = self._planner.plan(CycleCaps(max_dollars, max_turns), request)
            if not changes:
                return CapChangeOutcome(project=project)
            cleared = [change.field.value for change in changes if change.new is None]
            written = {
                change.field.value: change.new for change in changes if change.new is not None
            }
            # `(config - cleared) || written`: only the changed keys move.
            config = (
                projects.c["config"]
                .op("-", return_type=JSONB)(literal(cleared, ARRAY(Text)))
                .op("||", return_type=JSONB)(literal(written, JSONB))
            )
            write = (
                update(projects)
                .where(projects.c["id"] == project_id)
                .values(config=config, updated_at=func.now())
                .returning(*projects.c)
            )
            settled = self._project(project_id, (await conn.execute(write)).mappings().first())
            for change in changes:
                await self._appender.append(
                    conn, self._drafts.build(settled, change, by=by, account=account, at=at)
                )
            return CapChangeOutcome(project=settled, changes=changes)

    def _project(self, project_id: UUID, row: Mapping[Any, Any] | None) -> ProjectRecord:
        if row is None:
            raise UnknownProject(f"unknown project {project_id}")
        return self._rows.to_record(dict(row))
