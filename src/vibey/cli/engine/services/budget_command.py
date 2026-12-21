# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from uuid import UUID

import typer

from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.cli.engine.services.interfaces.budget_command_interface import BudgetCommandInterface
from vibey.cli.engine.services.interfaces.budget_presenter_interface import BudgetPresenterInterface
from vibey.domain.engine.models.cap_field import CapField
from vibey.domain.engine.models.invalid_budget_change import InvalidBudgetChange
from vibey.domain.engine.services.budget_caps import BudgetCaps
from vibey.domain.engine.services.interfaces.cap_change_planner_interface import (
    CapChangePlannerInterface,
)


class BudgetCommand(BudgetCommandInterface):
    """Checks what it can before touching the database, opens the app, asks the one
    budget service, prints."""

    def __init__(
        self,
        *,
        presenter: BudgetPresenterInterface | None = None,
        planner: CapChangePlannerInterface = BudgetCaps.cap_change_planner(),
        open_app: Callable[
            [], AbstractAsyncContextManager[AppResources]
        ] = BootstrapSupport.build_app,
    ) -> None:
        from vibey.cli.engine.services.budget_support import BudgetSupport

        if presenter is None:
            presenter = BudgetSupport.budget_presenter()
        self._presenter = presenter
        self._planner = planner
        self._open_app = open_app

    async def show(self, project_id: UUID | None, *, all_projects: bool, as_json: bool) -> None:
        if all_projects and project_id is not None:
            raise typer.BadParameter(
                "name a PROJECT_ID or give --all, not both", param_hint="--all"
            )
        async with self._open_app() as resources:
            if all_projects:
                budgets = await resources.project_budgets.show_all()
                text = (
                    self._presenter.budgets_json(budgets)
                    if as_json
                    else "\n".join(self._presenter.budgets(budgets))
                )
            else:
                target = await self._project(resources, project_id)
                budget = await resources.project_budgets.show(target)
                text = (
                    self._presenter.budget_json(budget)
                    if as_json
                    else "\n".join(self._presenter.budget(budget))
                )
        typer.echo(text)

    async def set(
        self,
        project_id: UUID | None,
        *,
        max_dollars: float | None,
        max_turns: int | None,
        by: str | None,
    ) -> None:
        self._usage(
            lambda: self._planner.setting(max_dollars=max_dollars, max_turns=max_turns),
            "--max-cycle-dollars / --max-cycle-turns",
        )
        self._usage(lambda: self._planner.actor(by, account=""), "--by")
        async with self._open_app() as resources:
            target = await self._project(resources, project_id)
            change = await resources.project_budgets.set_caps(
                target, max_dollars=max_dollars, max_turns=max_turns, by=by
            )
        typer.echo("\n".join(self._presenter.change(change)))

    async def clear(
        self,
        project_id: UUID | None,
        *,
        dollars: bool,
        turns: bool,
        both: bool,
        by: str | None,
    ) -> None:
        caps = frozenset(
            cap
            for cap, named in (
                (CapField.MAX_CYCLE_DOLLARS, dollars or both),
                (CapField.MAX_CYCLE_TURNS, turns or both),
            )
            if named
        )
        self._usage(lambda: self._planner.clearing(caps), "--dollars / --turns / --all")
        self._usage(lambda: self._planner.actor(by, account=""), "--by")
        async with self._open_app() as resources:
            target = await self._project(resources, project_id)
            change = await resources.project_budgets.clear_caps(target, caps, by=by)
        typer.echo("\n".join(self._presenter.change(change)))

    @staticmethod
    def _usage(check: Callable[[], object], hint: str) -> None:
        """A request vibey would refuse is a usage error (exit 2), found before anything
        is opened, rather than a refusal (exit 3) found after."""
        try:
            check()
        except InvalidBudgetChange as exc:
            raise typer.BadParameter(str(exc), param_hint=hint) from exc

    @staticmethod
    async def _project(resources: AppResources, project_id: UUID | None) -> UUID:
        # The resolution, messages and exit codes every project-scoped command gives
        # (`vibey cost`, `vibey queue`): the latest project when none is named, and exit
        # 1 when there is none or the id names nothing. They share no helper to call
        # yet; this is the same rule, not a new one.
        if project_id is None:
            latest = await resources.projects.get_latest()
            if latest is None:
                typer.echo("no projects found; create one with `vibey new` first")
                raise typer.Exit(1)
            return latest.project_id
        if await resources.projects.get(project_id) is None:
            typer.echo(f"unknown project {project_id}")
            raise typer.Exit(1)
        return project_id
