# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey design skip`: build what has been said so far, without finishing DESIGN."""

from collections.abc import Callable, Mapping, Sequence
from contextlib import AbstractAsyncContextManager
from pathlib import Path
from typing import cast
from uuid import UUID

import typer

from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.cli.engine.models.direct_start import DirectStart
from vibey.cli.engine.services.cli_composition import CliComposition
from vibey.cli.engine.services.direct_start_reader import DirectStartReader
from vibey.cli.engine.services.interfaces.design_skip_command_interface import (
    DesignSkipCommandInterface,
)
from vibey.cli.engine.services.interfaces.direct_start_reader_interface import (
    DirectStartReaderInterface,
)
from vibey.domain.engine.models.design_skip_refused import DesignSkipRefused
from vibey.domain.engine.services.design_spec import DesignSpec


class DesignSkipCommand(DesignSkipCommandInterface):
    def __init__(
        self,
        *,
        open_app: Callable[[], AbstractAsyncContextManager[AppResources]] = CliComposition.composed,
        reader: DirectStartReaderInterface = DirectStartReader(),
    ) -> None:
        self._open_app = open_app
        self._reader = reader

    async def skip(
        self,
        project_id: UUID,
        *,
        checks: Sequence[str],
        plan: Path | None,
        dry_run: bool,
        by: str | None,
    ) -> None:
        async with self._open_app() as resources:
            service = resources.design_skip
            project = await service.project(project_id)
            start = await self._start(
                await service.task(project_id),
                checks=checks,
                plan=plan,
                repo=project.repo_path,
                config=project.config,
            )
            # `_start` uses `task` or `plan`, which always write a spec.
            spec = cast(DesignSpec, start.spec)
            if dry_run:
                report = await service.preview(project_id)
                typer.echo(f"would build:\n{spec.objective}")
                typer.echo(f"check: {'; '.join(start.checks)}")
                typer.echo(
                    f"would cancel {report.unfinished_jobs} DESIGN job(s), "
                    f"{report.running_jobs} of them running, and withdraw "
                    f"{report.open_gates} open question(s)"
                )
                typer.echo("nothing changed: run again without --dry-run")
                return
            await service.skip(project, spec=spec, direct=start.direct, by=by or "operator")
        typer.echo(f"project {project_id}\ndesign skipped; entered build")
        typer.echo(f"check: {'; '.join(start.checks)}")
        typer.echo(f"next: vibey worker --project {project_id}")

    async def _start(
        self,
        task: str,
        *,
        checks: Sequence[str],
        plan: Path | None,
        repo: Path,
        config: Mapping[str, object],
    ) -> DirectStart:
        try:
            if plan is not None:
                return self._reader.plan(plan, config=config)
            if not task:
                raise DesignSkipRefused(
                    "this project has no intake to build from: give your own work with --plan"
                )
            return self._reader.task(task, checks=checks, repo=repo, config=config)
        except (OSError, ValueError, KeyError) as exc:
            raise DesignSkipRefused(str(exc)) from exc
