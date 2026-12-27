# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Iterable
from uuid import UUID

from vibey.application.engine.contracts.budget_change import BudgetChange
from vibey.application.engine.contracts.project_budget import ProjectBudget
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.models.project_budget_support import ProjectBudgetSupport
from vibey.application.engine.services.interfaces.caller_identity_interface import (
    CallerIdentityInterface,
)
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.ledger_reader_interface import (
    LedgerReaderInterface,
)
from vibey.application.engine.services.interfaces.open_gate_reader_interface import (
    OpenGateReaderInterface,
)
from vibey.application.engine.services.interfaces.project_budget_service_interface import (
    ProjectBudgetServiceInterface,
)
from vibey.application.engine.services.interfaces.project_budget_store_interface import (
    ProjectBudgetStoreInterface,
)
from vibey.application.engine.services.interfaces.project_reader_interface import (
    ProjectReaderInterface,
)
from vibey.application.engine.services.ledger_budget_source import LedgerBudgetSource
from vibey.application.engine.services.ledger_snapshot import LedgerSnapshot
from vibey.domain.engine.contracts.cap_request import CapRequest
from vibey.domain.engine.models.cap_field import CapField
from vibey.domain.engine.models.unknown_project import UnknownProject
from vibey.domain.engine.services.budget_caps import BudgetCaps
from vibey.domain.engine.services.interfaces.budget_cap_history_interface import (
    BudgetCapHistoryInterface,
)
from vibey.domain.engine.services.interfaces.cap_change_planner_interface import (
    CapChangePlannerInterface,
)
from vibey.domain.engine.services.interfaces.ledger_spend_rule_interface import (
    LedgerSpendRuleInterface,
)
from vibey.domain.engine.services.phase_timing import PhaseTiming


class ProjectBudgetService(ProjectBudgetServiceInterface):
    """Declared by `interfaces/project_budget.py::ProjectBudgetServiceInterface`."""

    def __init__(
        self,
        *,
        projects: ProjectReaderInterface,
        ledger: LedgerReaderInterface,
        store: ProjectBudgetStoreInterface,
        gates: OpenGateReaderInterface,
        caller: CallerIdentityInterface,
        clock: ClockInterface,
        planner: CapChangePlannerInterface = BudgetCaps.cap_change_planner(),
        history: BudgetCapHistoryInterface = BudgetCaps.budget_cap_history(),
        spend_rule: LedgerSpendRuleInterface = PhaseTiming.ledger_spend_rule(),
    ) -> None:
        self._projects = projects
        self._ledger = ledger
        self._store = store
        self._gates = gates
        self._caller = caller
        self._clock = clock
        self._planner = planner
        self._history = history
        self._spend_rule = spend_rule

    async def show(self, project_id: UUID) -> ProjectBudget:
        project = await self._projects.get(project_id)
        if project is None:
            raise UnknownProject(f"unknown project {project_id}")
        return await self._budget(project)

    async def show_all(self) -> tuple[ProjectBudget, ...]:
        return tuple([await self._budget(project) for project in await self._projects.list_all()])

    async def set_caps(
        self,
        project_id: UUID,
        *,
        max_dollars: float | None = None,
        max_turns: int | None = None,
        by: str | None = None,
    ) -> BudgetChange:
        request = self._planner.setting(max_dollars=max_dollars, max_turns=max_turns)
        return await self._change(project_id, request, by)

    async def clear_caps(
        self, project_id: UUID, caps: Iterable[CapField], *, by: str | None = None
    ) -> BudgetChange:
        request = self._planner.clearing(caps)
        return await self._change(project_id, request, by)

    async def _change(
        self, project_id: UUID, request: CapRequest, label: str | None
    ) -> BudgetChange:
        account = self._caller.current().name
        by = self._planner.actor(label, account=account)
        outcome = await self._store.apply(
            project_id, request, by=by, account=account, at=self._clock.now()
        )
        parked = tuple(
            gate
            for gate in await self._gates.open_for_project(project_id)
            if gate.kind == ProjectBudgetSupport.BUDGET_GATE_KIND
        )
        return BudgetChange(
            after=await self._budget(outcome.project),
            by=by,
            changes=outcome.changes,
            parked=parked,
        )

    async def _budget(self, project: ProjectRecord) -> ProjectBudget:
        events = await self._ledger.all_for_project(project.project_id)
        max_dollars, max_turns = LedgerBudgetSource.caps_from_config(project.config)
        source = LedgerBudgetSource(
            LedgerSnapshot(events),
            max_dollars=max_dollars,
            max_turns=max_turns,
            spend_rule=self._spend_rule,
        )
        return ProjectBudget(
            project_id=project.project_id,
            name=project.name,
            cycle=project.cycle,
            budget=await source.current(project.project_id, project.cycle),
            history=self._history.entries(events),
        )
