# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import asyncio
from collections.abc import Mapping
from pathlib import Path
from typing import Any, NoReturn
from uuid import UUID

from sqlalchemy import Executable, Select, func, insert, literal_column, select, update
from sqlalchemy.ext.asyncio import AsyncConnection

from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.services.interfaces.notification_sink_interface import (
    NotificationSinkInterface,
)
from vibey.domain.engine.models.checkout_held import CheckoutHeld
from vibey.domain.engine.models.phase import Phase
from vibey.infrastructure.engine.models.project_row_mapper import (
    ProjectRowMapper,
)
from vibey.infrastructure.engine.repositories.fleet_ledger_project import FleetLedgerProject
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_project_repository_interface import (
    PostgresProjectRepositoryInterface,
)
from vibey.infrastructure.engine.repositories.ledger_repository import LedgerRepository
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables
from vibey.infrastructure.engine.repositories.project_repository import ProjectRepository
from vibey.infrastructure.engine.services.interfaces.event_appender_interface import (
    EventAppenderInterface,
)
from vibey.infrastructure.engine.services.interfaces.phase_transitioned_draft_builder_interface import (
    PhaseTransitionedDraftBuilderInterface,
)


class PostgresProjectRepository(PostgresProjectRepositoryInterface):
    def __init__(
        self,
        orm: PostgresOrmInterface,
        *,
        appender: EventAppenderInterface = LedgerRepository.default_event_appender(),
        drafts: PhaseTransitionedDraftBuilderInterface | None = None,
        rows: ProjectRowMapper | None = None,
        notifications: NotificationSinkInterface | None = None,
    ) -> None:
        if drafts is None:
            drafts = ProjectRepository.default_transition_drafts()
        if rows is None:
            rows = ProjectRepository.project_rows()
        self._orm = orm
        self._projects = OrmTables().table("project")
        self._events = appender
        self._drafts = drafts
        self._rows = rows
        self._notifications = notifications

    @staticmethod
    def _notification_failed(result: Mapping[str, object]) -> bool:
        if result.get("enabled") is not True:
            return False
        if result.get("error"):
            return True
        webhooks = result.get("webhooks")
        return isinstance(webhooks, list) and any(delivery is False for delivery in webhooks)

    async def create(
        self,
        name: str,
        repo_path: Path,
        *,
        max_cycles: int,
        config: Mapping[str, object],
    ) -> ProjectRecord:
        """Insert a project in `intake` at `repo_path`, resolved to an absolute path.

        A checkout held by a live project -- any phase but `abandoned` and `done` --
        refuses the insert (`project_repo_live_uniq`, migration 0030), and the refusal is
        raised as `CheckoutHeld` naming the holder's id and phase, never as the driver's
        unique violation. A checkout whose every earlier project was abandoned or finished
        is free: those rows stay, readable by id, and the new project is simply created
        beside them. Any other unique violation is not this rule's and is raised unchanged.
        """
        path = str(repo_path.resolve())
        statement = (
            insert(self._projects)
            .values(name=name, repo_path=path, max_cycles=max_cycles, config=dict(config))
            .returning(*self._projects.c)
        )
        # Gathered, not awaited in a `try`: an error leaving SQLAlchemy's greenlet
        # silences line tracing until the frame is next resumed (see the migrator).
        outcomes = await asyncio.gather(self._first(statement), return_exceptions=True)
        outcome: Mapping[str, Any] | BaseException | None = outcomes[0]
        if isinstance(outcome, BaseException):
            await self._refuse(path, outcome)
        if outcome is None:
            raise LookupError("project insert returned no row")
        return self._rows.to_record(outcome)

    async def get(self, project_id: UUID) -> ProjectRecord | None:
        row = await self._first(select(self._projects).where(self._projects.c["id"] == project_id))
        return self._rows.to_record(row) if row is not None else None

    async def get_latest(self) -> ProjectRecord | None:
        """The newest project, what a command given no `PROJECT_ID` acts on: `created_at`
        descending, then id, the order `list_all` lists in, so a tie has one answer.

        Not a lookup by checkout, and deliberately not filtered by phase: an abandoned
        project is still the latest when it is the newest. Where an abandoned and a live
        project share a checkout the live one is always the newer -- a checkout is only
        free to take once every project before it there was abandoned or finished -- so of the two it
        is the live one this returns.

        The fleet ledger project is never the answer (#646): it holds measurements, not work.
        """
        statement = self._newest_first().where(
            self._projects.c["repo_path"].not_like(f"{FleetLedgerProject.REPO_PATH_PREFIX}%")
        )
        row = await self._first(statement.limit(1))
        return self._rows.to_record(row) if row is not None else None

    async def list_all(self) -> tuple[ProjectRecord, ...]:
        """Every project, newest first: `created_at` descending, then id, so two projects
        created in one instant still come back in one order every time.

        Read through the shared row mapper, so a project in a phase a newer vibey wrote
        is listed with its stored text (vibey#287) rather than taking the listing down.
        """
        async with self._orm.connect() as conn:
            rows = (await conn.execute(self._newest_first())).mappings().all()
        return tuple(self._rows.to_record(row) for row in rows)

    def _newest_first(self) -> Select[Any]:
        return select(self._projects).order_by(
            self._projects.c["created_at"].desc(), self._projects.c["id"].desc()
        )

    async def _first(self, statement: Executable) -> Mapping[str, Any] | None:
        """The statement's first row, in a transaction of its own: committed, for the insert."""
        async with self._orm.transaction() as conn:
            row = (await conn.execute(statement)).mappings().first()
        return None if row is None else dict(row)

    async def _refuse(
        self, path: str, failure: BaseException, *, reopening: bool = False
    ) -> NoReturn:
        """Raise what a failed insert means. A second live project at `path` is
        `CheckoutHeld`, naming the holder; any other error the database raised is the
        driver's own, unwrapped; anything else is itself."""
        driver = getattr(getattr(failure, "orig", None), "__cause__", None)
        # The server's errors carry a SQLSTATE; anything else is not the database's answer.
        if driver is None or not hasattr(driver, "sqlstate"):
            raise failure
        unique_violation = "23505"
        if (
            driver.sqlstate != unique_violation
            or driver.constraint_name != ProjectRepository.LIVE_CHECKOUT_INDEX
        ):
            raise driver
        # The failed insert's transaction is gone, so this reads on its own. At most one
        # row can match -- the index this lookup mirrors guarantees it, and the literal
        # is what lets the planner prove the partial index serves it.
        holder = await self._first(
            select(self._projects).where(
                self._projects.c["repo_path"] == path,
                self._projects.c["phase"].not_in(
                    (literal_column("'abandoned'"), literal_column("'done'"))
                ),
            )
        )
        raise CheckoutHeld(
            path,
            holder_id=holder["id"] if holder is not None else None,
            holder_phase=holder["phase"] if holder is not None else None,
            reopening=reopening,
        ) from driver

    async def transition(
        self,
        project_id: UUID,
        *,
        expected: Phase,
        to: Phase,
        cycle: int | None = None,
        guard: str | None = None,
    ) -> ProjectRecord:
        """Compare-and-set the phase and ledger the move in ONE transaction.

        The six-phase model is the product and the ledger is its evidence, so
        every real move has to leave a `PhaseTransitioned` behind. Appending
        after the CAS had committed would lose the event whenever the worker
        died in between, and an append-only ledger has no way to put a lost
        event back where it belonged.

        A move already made is a replay, not a conflict (#1888): a redelivered job
        finds the row in `to` (at `cycle`, when one is named), gets the project back
        as it stands, and nothing is written or announced twice. Any other phase
        raises `ValueError`.

        `guard` is the caller's name for the rule that permitted the move (the
        `reason` it handed `evaluate_transition`); it is recorded verbatim in
        the payload and defaults to None rather than to any phrase this layer
        invents on the caller's behalf.
        """
        async with self._orm.transaction() as conn:
            # Locked, so a concurrent move cannot land between this read and the CAS.
            locked = select(self._projects).where(self._projects.c["id"] == project_id)
            row = (await conn.execute(locked.with_for_update())).mappings().first()
            if (
                row is not None
                and expected is not to
                and row["phase"] == to.value
                and (cycle is None or row["cycle"] == cycle)
            ):
                return self._rows.to_record(dict(row))
            # Gathered for the reason `create` gives. Only leaving `done` can take back a
            # checkout another project now holds.
            moved = await asyncio.gather(
                self.transition_on(
                    conn, project_id, expected=expected, to=to, cycle=cycle, guard=guard
                ),
                return_exceptions=True,
            )
            settled = moved[0]
            if isinstance(settled, BaseException):
                if row is None or expected is not Phase.DONE:
                    raise settled
                await self._refuse(row["repo_path"], settled, reopening=True)
        await self.announce(settled, expected=expected)
        return settled

    async def transition_on(
        self,
        conn: AsyncConnection,
        project_id: UUID,
        *,
        expected: Phase,
        to: Phase,
        cycle: int | None = None,
        guard: str | None = None,
        attribution: Mapping[str, object] | None = None,
    ) -> ProjectRecord:
        """The compare-and-set and its `PhaseTransitioned`, on the caller's connection and
        inside the caller's transaction: `transition` wraps it in its own, and a store
        whose move is one part of a larger change (`vibey abandon`) runs it in that
        change's, so the move, its event and the rest commit or roll back together.
        Announcing the move is the caller's, once its transaction has committed."""
        values: dict[str, object] = {"phase": to.value, "updated_at": func.now()}
        if cycle is not None:
            values["cycle"] = cycle
        statement = (
            update(self._projects)
            .where(
                self._projects.c["id"] == project_id,
                self._projects.c["phase"] == expected.value,
            )
            .values(values)
            .returning(*self._projects.c)
        )
        row = (await conn.execute(statement)).mappings().first()
        if row is None:
            raise ValueError(f"project {project_id} is not in expected phase {expected.value!r}")
        settled = self._rows.to_record(dict(row))
        await self._events.append(
            conn, self._drafts.build(settled, expected, guard, attribution=attribution)
        )
        return settled

    async def announce(self, settled: ProjectRecord, *, expected: Phase) -> None:
        """Tells the configured notification sink a committed move landed. Delivery never
        undoes the move: a failure is logged, never raised."""
        if self._notifications is None:
            return
        done = settled.phase is Phase.DONE
        kind = "run_completed" if done else "phase_transitioned"
        title = "Run Completed" if done else "Phase Transitioned"
        message = (
            f"Project completed in cycle {settled.cycle}"
            if done
            else f"Project entered {settled.phase.value}"
        )
        try:
            result = await self._notifications.notify(
                project_id=settled.project_id,
                kind=kind,
                title=title,
                message=message,
                payload={
                    "from": expected.value,
                    "to": settled.phase.value,
                    "cycle": settled.cycle,
                },
                config=settled.config,
            )
            if self._notification_failed(result):
                ProjectRepository.logger.warning(
                    "notification delivery failed for project %s: %s",
                    settled.project_id,
                    result,
                )
        except Exception as exc:  # noqa: BLE001 - delivery cannot undo a committed transition
            ProjectRepository.logger.warning(
                "notification delivery raised for project %s: %s",
                settled.project_id,
                exc,
            )
