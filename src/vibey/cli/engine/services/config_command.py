# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey config refresh`: read the project's `vibey.toml` again."""

import json
from collections.abc import Callable, Mapping, Sequence
from contextlib import AbstractAsyncContextManager
from uuid import UUID

import typer

from vibey.application.engine.contracts.config_refresh_report import ConfigRefreshReport
from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.cli.engine.services.cli_composition import CliComposition
from vibey.cli.engine.services.interfaces.config_command_interface import ConfigCommandInterface
from vibey.domain.engine.models.config_refresh_refused import ConfigRefreshRefused
from vibey.domain.engine.models.config_table_change import ConfigTableChange
from vibey.domain.engine.services.config_refresh import ConfigRefresh
from vibey.domain.engine.services.hub_scope_support import HubScopeSupport
from vibey.infrastructure.engine.services.config_loader import ConfigLoader
from vibey.infrastructure.engine.services.interfaces.worker_stopper_interface import (
    WorkerStopperInterface,
)
from vibey.infrastructure.engine.services.worker_stopper import WorkerStopper


class ConfigCommand(ConfigCommandInterface):
    def __init__(
        self,
        *,
        open_app: Callable[[], AbstractAsyncContextManager[AppResources]] = CliComposition.composed,
        workers: WorkerStopperInterface | None = None,
    ) -> None:
        self._open_app = open_app
        self._workers = workers

    async def refresh(
        self,
        project_id: UUID,
        *,
        tables: Sequence[str],
        replan: bool,
        reason: str,
        by: str | None,
        yes: bool,
        as_json: bool,
    ) -> None:
        chosen = ConfigRefresh().tables(tables)
        async with self._open_app() as resources:
            project = await resources.projects.get(project_id)
            if project is None:
                typer.echo(f"unknown project {project_id}")
                raise typer.Exit(1)
            path = project.repo_path / "vibey.toml"
            if not path.is_file():
                # A missing file would read as every table removed.
                raise ConfigRefreshRefused(f"no vibey.toml at {path}")
            declared = ConfigLoader.load_runtime_config_from_path(path)
            service = resources.project_config_refresh
            if yes:
                self._require_no_worker(project_id)
                report = await service.refresh(
                    project_id,
                    declared=declared,
                    tables=chosen,
                    replan=replan,
                    reason=reason,
                    by=by,
                )
            else:
                report = await service.preview(
                    project_id, declared=declared, tables=chosen, replan=replan
                )
            waiting = await self._deployment_gate(resources, project_id, declared, chosen)
        others = ConfigRefresh().changes(
            report.project.config,
            declared,
            tuple(name for name in ConfigRefresh.TABLES if name not in chosen),
        )
        kept = ConfigRefresh().held_back(report.project.config, declared)
        typer.echo(
            self._json(report, others, kept, waiting)
            if as_json
            else "\n".join(self._lines(report, declared, chosen, others, kept, waiting))
        )

    async def _deployment_gate(
        self,
        resources: AppResources,
        project_id: UUID,
        declared: Mapping[str, object],
        chosen: Sequence[str],
    ) -> UUID | None:
        """The deployment question already put to a person, when this refresh says to skip it:
        the setting only stops it being asked, so an open one is still theirs to answer."""
        deploy = declared.get("deploy")
        if "deploy" not in chosen or not (isinstance(deploy, Mapping) and deploy.get("skip")):
            return None
        for gate in await resources.gates.open_for_project(project_id):
            if gate.kind == "choice" and gate.options == HubScopeSupport.DEPLOYMENT_OPT_IN_OPTIONS:
                return gate.gate_id
        return None

    def _require_no_worker(self, project_id: UUID) -> None:
        """A worker reads these settings when it starts, so one left running would go on
        using the old ones."""
        workers = self._workers or WorkerStopper()
        running = workers.plan(str(project_id), include_shared=True).workers
        if running:
            pids = ", ".join(str(row.pid) for row in running)
            raise ConfigRefreshRefused(
                f"a vibey worker is running (pid {pids}) and reads settings only when it "
                "starts: stop it first (`vibey recover --stop-workers`)"
            )

    @staticmethod
    def _json(
        report: ConfigRefreshReport,
        others: Sequence[ConfigTableChange],
        kept: Sequence[str],
        waiting: UUID | None,
    ) -> str:
        return json.dumps(
            {
                "project_id": str(report.project.project_id),
                "cycle": report.project.cycle,
                "tables": {change.table: list(change.keys) for change in report.changes},
                "replanned": report.replan and report.written,
                "written": report.written,
                "not_refreshed": {change.table: list(change.keys) for change in others},
                "blockers": list(report.blockers),
                "unfinished_jobs": report.unfinished_jobs,
                "open_gates": report.open_gates,
                "held_back": list(kept),
                "deployment_gate": None if waiting is None else str(waiting),
            },
            sort_keys=True,
        )

    def _lines(
        self,
        report: ConfigRefreshReport,
        declared: dict[str, object],
        chosen: Sequence[str],
        others: Sequence[ConfigTableChange],
        kept: Sequence[str],
        waiting: UUID | None,
    ) -> list[str]:
        lines: list[str] = []
        for change in report.changes:
            lines.append(f"[{change.table}]")
            after = declared.get(change.table)
            for key in change.keys:
                value = after.get(key) if isinstance(after, dict) else None
                lines.append(f"  {key} = {'(removed)' if value is None else json.dumps(value)}")
        if not report.changes:
            lines.append(f"nothing to change in {', '.join(f'[{name}]' for name in chosen)}")
        lines.extend(
            f"[{change.table}] also differs and was not refreshed: add --table {change.table}"
            for change in others
        )
        lines.extend(f"{key} stays as stored: a refresh does not change it" for key in kept)
        if waiting is not None:
            lines.append(
                "the deployment question is already open and stays yours: "
                f"vibey answer {waiting} --choice local_only"
            )
        if report.replan:
            cycle = report.project.cycle if report.written else report.project.cycle + 1
            lines.extend(self._replan_lines(report, cycle))
        lines.extend(f"blocked: {blocker}" for blocker in report.blockers)
        if report.written:
            lines.append("written; start a worker to use it")
        elif report.changes or report.replan:
            lines.append("nothing written: add --yes to apply")
        return lines

    @staticmethod
    def _replan_lines(report: ConfigRefreshReport, cycle: int) -> list[str]:
        if report.written:
            return [f"planned again as cycle {cycle}"]
        cap = "no cap" if report.cap_dollars is None else f"${report.cap_dollars:.2f}"
        return [
            f"plans BUILD again as cycle {cycle}: cancels {report.unfinished_jobs} unfinished "
            f"job(s) and withdraws {report.open_gates} open gate(s)",
            f"cycle {report.project.cycle} spent ${report.spent_dollars:.2f}; the new cycle "
            f"starts with the whole cap again ({cap})",
            f"the new cycle builds from your checkout: work on this cycle's branches "
            f"(vibey/{report.project.project_id.hex[:8]}/{report.project.cycle}/*) is kept "
            "but not carried over",
        ]
