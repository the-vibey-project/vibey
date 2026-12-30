# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Refreshing an existing project's settings from its `vibey.toml`."""

from collections.abc import Mapping, Sequence
from dataclasses import replace
from uuid import UUID

from vibey.application.engine.contracts.config_refresh_report import ConfigRefreshReport
from vibey.application.engine.services.interfaces.caller_identity_interface import (
    CallerIdentityInterface,
)
from vibey.application.engine.services.interfaces.design_spec_repository_interface import (
    DesignSpecRepositoryInterface,
)
from vibey.application.engine.services.interfaces.project_budget_service_interface import (
    ProjectBudgetServiceInterface,
)
from vibey.application.engine.services.interfaces.project_config_refresh_interface import (
    ProjectConfigRefreshInterface,
)
from vibey.application.engine.services.interfaces.project_config_store_interface import (
    ProjectConfigStoreInterface,
)
from vibey.domain.engine.models.config_refresh_refused import ConfigRefreshRefused
from vibey.domain.engine.services.design_spec import DesignSpec


class ProjectConfigRefresh(ProjectConfigRefreshInterface):
    def __init__(
        self,
        *,
        store: ProjectConfigStoreInterface,
        specs: DesignSpecRepositoryInterface,
        budgets: ProjectBudgetServiceInterface,
        caller: CallerIdentityInterface,
    ) -> None:
        self._store = store
        self._specs = specs
        self._budgets = budgets
        self._caller = caller

    async def preview(
        self,
        project_id: UUID,
        *,
        declared: Mapping[str, object],
        tables: Sequence[str],
        replan: bool,
    ) -> ConfigRefreshReport:
        report, _ = await self._judge(project_id, declared=declared, tables=tables, replan=replan)
        return report

    async def _judge(
        self,
        project_id: UUID,
        *,
        declared: Mapping[str, object],
        tables: Sequence[str],
        replan: bool,
    ) -> tuple[ConfigRefreshReport, DesignSpec | None]:
        """The report and, when replanning, the spec the next cycle is planned from."""
        report = await self._store.preview(
            project_id, declared=declared, tables=tables, replan=replan
        )
        if not replan:
            return report, None
        blockers = report.blockers
        spec = await self._specs.load(project_id, report.project.cycle)
        if spec is None:
            blockers += ("this cycle has no accepted design spec to plan again from",)
        budget = (await self._budgets.show(project_id)).budget
        judged = replace(
            report,
            blockers=blockers,
            spent_dollars=budget.dollars_spent,
            cap_dollars=budget.max_dollars,
        )
        return judged, spec

    async def refresh(
        self,
        project_id: UUID,
        *,
        declared: Mapping[str, object],
        tables: Sequence[str],
        replan: bool,
        reason: str,
        by: str | None,
    ) -> ConfigRefreshReport:
        if replan and not reason.strip():
            raise ConfigRefreshRefused("--replan needs --reason: it cancels work")
        judged, spec = await self._judge(
            project_id, declared=declared, tables=tables, replan=replan
        )
        if judged.blockers:
            raise ConfigRefreshRefused("; ".join(judged.blockers))
        if not judged.changes and not replan:
            return judged
        if spec is not None:
            # A file, so it cannot join the store's transaction. Writing it first is safe:
            # nothing reads the next cycle's spec until that cycle's plan is queued.
            await self._specs.save(project_id, judged.project.cycle + 1, spec)
        account = self._caller.current().name
        written = await self._store.refresh(
            project_id,
            declared=declared,
            tables=tables,
            replan=replan,
            reason=reason.strip(),
            by=(by or "").strip() or account,
            account=account,
        )
        return replace(written, spent_dollars=judged.spent_dollars, cap_dollars=judged.cap_dollars)
