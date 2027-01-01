# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey plan show`, `set-command` and `remove-dependency`: read what BUILD will run, and
correct it before it runs."""

import shlex
from collections.abc import Callable, Mapping
from contextlib import AbstractAsyncContextManager
from datetime import UTC, datetime
from typing import NoReturn
from uuid import UUID

import typer

from vibey.application.engine.contracts.engine_event import EngineEvent
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.cli.engine.services.cli_composition import CliComposition
from vibey.cli.engine.services.interfaces.plan_command_interface import PlanCommandInterface
from vibey.domain.engine.models.declared_runner import DeclaredRunner
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.services.declared_runner_rules import DeclaredRunnerRules
from vibey.domain.engine.services.delivery_correlation import DeliveryCorrelation


class PlanCommand(PlanCommandInterface):
    """A command is changed on every job of the item that has yet to run, and the change is
    recorded in the ledger. A running or finished job is never rewritten."""

    KINDS = ("build.implement", "build.verify", "build.integrate")

    def __init__(
        self,
        *,
        open_app: Callable[[], AbstractAsyncContextManager[AppResources]] | None = None,
    ) -> None:
        self._open_app = open_app or CliComposition.composed
        self._open_reader = open_app or CliComposition.reading

    async def show(self, project_id: UUID) -> None:
        async with self._open_reader() as resources:
            project = await resources.projects.get(project_id)
            if project is None:
                self._fail(f"no project {project_id}")
            jobs = await resources.jobs.list_for_cycle(
                project_id, cycle=project.cycle, kind=PlanCommand.KINDS[0]
            )
        if not jobs:
            typer.echo(f"nothing is planned for cycle {project.cycle}")
        for job in jobs:
            title = job.payload.get("title", "")
            typer.echo(f"{job.work_item_id} [{job.state.value}] {title}")
            for number, command in enumerate(self._commands(job), 1):
                typer.echo(f"  [{number}] {command}")

    async def set_command(self, project_id: UUID, item: str, number: int, command: str) -> None:
        try:
            words = shlex.split(command)
        except ValueError as exc:
            self._fail(f"the command cannot be split: {exc}")
        if not words:
            self._fail("the command is empty")
        async with self._open_app() as resources:
            project = await resources.projects.get(project_id)
            if project is None:
                self._fail(f"no project {project_id}")
            runner = DeclaredRunner.from_config(project.config)
            if problem := DeclaredRunnerRules().problem(runner, words):
                self._fail(f"{command!r} {problem}")
            jobs = [
                job
                for kind in PlanCommand.KINDS
                for job in await resources.jobs.list_for_cycle(
                    project_id, cycle=project.cycle, kind=kind
                )
                if job.work_item_id == item
                and job.state not in (JobState.SUCCEEDED, JobState.CANCELLED, JobState.FAILED)
            ]
            if not jobs:
                self._fail(f"no job of item {item!r} is waiting to run")
            if any(job.state is JobState.LEASED for job in jobs):
                self._fail(f"item {item!r} is running: stop its worker first")
            changed: list[JobRecord] = []
            old = ""
            for job in jobs:
                commands = list(self._commands(job))
                if not 1 <= number <= len(commands):
                    self._fail(f"item {item!r} has {len(commands)} command(s); no number {number}")
                old, commands[number - 1] = commands[number - 1], command
                verification = job.payload.get("verification")
                kept = dict(verification) if isinstance(verification, Mapping) else {}
                payload = {**job.payload, "verification": {**kept, "commands": commands}}
                if await resources.jobs.replace_payload(job.id, payload):
                    changed.append(job)
            if not changed:
                self._fail(f"item {item!r} started while it was being changed: nothing changed")
            await self._record(
                resources,
                project,
                changed[0],
                decision_id=f"d_plan_command_{item}_{number}",
                title=f"a person changed command {number} of work item {item!r}",
                choice=command,
                rationale=f"it was {old!r}",
                item=item,
            )
        typer.echo(f"{item} [{number}] {command}")

    async def remove_dependency(self, project_id: UUID, item: str, dependency: str) -> None:
        async with self._open_app() as resources:
            project = await resources.projects.get(project_id)
            if project is None:
                self._fail(f"no project {project_id}")
            jobs = await resources.jobs.list_for_cycle(
                project_id, cycle=project.cycle, kind=PlanCommand.KINDS[0]
            )
            mine = [job for job in jobs if job.work_item_id == item]
            if not mine:
                self._fail(f"no job of item {item!r} is planned")
            job = mine[0]
            needs = self._strings(job.payload.get("depends_on_items"))
            if dependency not in needs:
                self._fail(f"item {item!r} does not wait for {dependency!r}")
            why = job.payload.get("depends_why")
            payload = {
                **job.payload,
                "depends_on_items": [each for each in needs if each != dependency],
                "depends_why": {
                    each: reason
                    for each, reason in (why.items() if isinstance(why, Mapping) else ())
                    if each != dependency
                },
            }
            edges = [other.id for other in jobs if other.work_item_id == dependency]
            if not await resources.jobs.remove_dependencies(job.id, edges, payload):
                self._fail(f"item {item!r} has started: its dependencies stay as they were")
            await self._record(
                resources,
                project,
                job,
                decision_id=f"d_plan_dependency_{item}_{dependency}",
                title=f"a person stopped work item {item!r} waiting for {dependency!r}",
                choice="removed",
                rationale=f"it waited for {', '.join(needs)}",
                item=item,
            )
        typer.echo(f"{item} no longer waits for {dependency}")

    async def _record(
        self,
        resources: AppResources,
        project: ProjectRecord,
        job: JobRecord,
        *,
        decision_id: str,
        title: str,
        choice: str,
        rationale: str,
        item: str,
    ) -> None:
        await resources.build_ledger.record(
            project_id=project.project_id,
            cycle=project.cycle,
            job_id=job.id,
            engine_id=None,
            correlation_id=DeliveryCorrelation().for_project(project.project_id).value,
            event=EngineEvent(
                kind=EventKind.DECISION_RECORDED.value,
                at=datetime.now(UTC),
                payload={
                    "decision_id": decision_id,
                    "title": title,
                    "choice": choice,
                    "rationale": rationale,
                    "work_item_id": item,
                },
            ),
        )

    @staticmethod
    def _strings(value: object) -> tuple[str, ...]:
        return tuple(map(str, value)) if isinstance(value, (list, tuple)) else ()

    @staticmethod
    def _commands(job: JobRecord) -> tuple[str, ...]:
        verification = job.payload.get("verification")
        commands = verification.get("commands") if isinstance(verification, Mapping) else None
        if not isinstance(commands, (list, tuple)):
            return ()
        return tuple(str(command) for command in commands)

    @staticmethod
    def _fail(message: str) -> NoReturn:
        typer.echo(message, err=True)
        raise typer.Exit(code=2)
