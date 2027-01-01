# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A project repository in memory that refuses what PostgreSQL refuses."""

import json
from collections.abc import Iterable, Mapping
from dataclasses import replace
from pathlib import Path
from typing import Protocol
from uuid import UUID, uuid4

from tests.fakes.system import FakeClock
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.notification_sink_interface import (
    NotificationSinkInterface,
)
from vibey.domain.engine.models.checkout_held import CheckoutHeld
from vibey.domain.engine.models.phase import Phase
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.fleet_ledger_project import FleetLedgerProject
from vibey.infrastructure.engine.repositories.phase_transitioned_draft_builder import (
    PhaseTransitionedDraftBuilder,
)


class LedgerAppender(Protocol):
    async def append(self, draft: LedgerEventDraft) -> object: ...


class InMemoryProjectRepository:
    """Implements `ProjectRepositoryInterface`, `ProjectStoreInterface` and
    `ProjectTransitionerInterface`.

    Without a `ledger`, each move's draft lands in `transition_drafts`.
    """

    def __init__(
        self,
        *,
        clock: ClockInterface | None = None,
        ledger: LedgerAppender | None = None,
        notifications: NotificationSinkInterface | None = None,
        stored: Iterable[ProjectRecord] = (),
    ) -> None:
        self._clock = clock or FakeClock()
        self._ledger = ledger
        self._notifications = notifications
        # `stored` are rows already in the table, read back exactly as given.
        self._projects: dict[UUID, ProjectRecord] = {row.project_id: row for row in stored}
        self.transition_drafts: list[LedgerEventDraft] = []
        self.calls: list[str] = []

    async def create(
        self, name: str, repo_path: Path, *, max_cycles: int, config: Mapping[str, object]
    ) -> ProjectRecord:
        self.calls.append("create")
        path = repo_path.resolve()
        for holder in self._projects.values():
            if holder.repo_path == path and holder.phase not in (Phase.ABANDONED, Phase.DONE):
                raise CheckoutHeld(
                    str(path), holder_id=holder.project_id, holder_phase=holder.phase.value
                )
        now = self._clock.now()
        record = ProjectRecord(
            project_id=uuid4(),
            name=name,
            repo_path=path,
            phase=Phase.INTAKE,
            cycle=1,
            max_cycles=max_cycles,
            config=json.loads(json.dumps(dict(config))),
            created_at=now,
            updated_at=now,
        )
        return self._store(record)

    def write(self, record: ProjectRecord) -> ProjectRecord:
        """Writes a row over itself, as an UPDATE would; `projects`' constraints apply."""
        return self._store(record)

    async def get(self, project_id: UUID) -> ProjectRecord | None:
        self.calls.append("get")
        return self._projects.get(project_id)

    async def get_latest(self) -> ProjectRecord | None:
        self.calls.append("get_latest")
        prefix = FleetLedgerProject.REPO_PATH_PREFIX
        return next(
            (row for row in self._newest_first() if not str(row.repo_path).startswith(prefix)),
            None,
        )

    async def list_all(self) -> tuple[ProjectRecord, ...]:
        self.calls.append("list_all")
        return self._newest_first()

    async def transition(
        self,
        project_id: UUID,
        *,
        expected: Phase,
        to: Phase,
        cycle: int | None = None,
        guard: str | None = None,
    ) -> ProjectRecord:
        self.calls.append("transition")
        current = self._projects.get(project_id)
        if (
            current is not None
            and expected is not to
            and current.phase is to
            and (cycle is None or current.cycle == cycle)
        ):
            return current
        if current is None or current.phase != expected:
            raise ValueError(f"project {project_id} is not in expected phase {expected.value!r}")
        settled = self._store(
            replace(
                current,
                phase=to,
                cycle=current.cycle if cycle is None else cycle,
                updated_at=self._clock.now(),
            )
        )
        draft = PhaseTransitionedDraftBuilder().build(settled, expected, guard)
        if self._ledger is None:
            self.transition_drafts.append(draft)
        else:
            await self._ledger.append(draft)
        await self._announce(settled, expected)
        return settled

    def _store(self, record: ProjectRecord) -> ProjectRecord:
        if not 1 <= record.cycle <= record.max_cycles + 1:
            raise ValueError(f"cycle {record.cycle} is outside 1..max_cycles+1")
        self._projects[record.project_id] = record
        return record

    def _newest_first(self) -> tuple[ProjectRecord, ...]:
        return tuple(
            sorted(
                self._projects.values(),
                key=lambda p: (p.created_at, str(p.project_id)),
                reverse=True,
            )
        )

    async def _announce(self, settled: ProjectRecord, expected: Phase) -> None:
        if self._notifications is None:
            return
        done = settled.phase is Phase.DONE
        await self._notifications.notify(
            project_id=settled.project_id,
            kind="run_completed" if done else "phase_transitioned",
            title="Run Completed" if done else "Phase Transitioned",
            message=(
                f"Project completed in cycle {settled.cycle}"
                if done
                else f"Project entered {settled.phase.value}"
            ),
            payload={"from": expected.value, "to": settled.phase.value, "cycle": settled.cycle},
            config=settled.config,
        )
