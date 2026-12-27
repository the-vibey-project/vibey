# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Which project a command acts on when PROJECT_ID is optional (`engines`, `cost`).

With none given it is the newest. The two refusals keep the words and exit code they always
had (exit 1). In text mode they go to stdout, as before; under `--json` they go to stderr, so
stdout is only ever the document (#1686).
"""

from __future__ import annotations

import functools
from uuid import UUID

import typer

from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.cli.engine.services.interfaces.project_target_interface import ProjectTargetInterface


class ProjectTarget(ProjectTargetInterface):
    """Implements `ProjectTargetInterface`."""

    async def latest(self, resources: AppResources, *, as_json: bool) -> ProjectRecord:
        project = await resources.projects.get_latest()
        if project is None:
            typer.echo("no projects found; create one with `vibey new` first", err=as_json)
            raise typer.Exit(1)
        return project

    async def get(
        self, resources: AppResources, project_id: UUID, *, as_json: bool
    ) -> ProjectRecord:
        project = await resources.projects.get(project_id)
        if project is None:
            typer.echo(f"unknown project {project_id}", err=as_json)
            raise typer.Exit(1)
        return project

    @classmethod
    @functools.cache
    def project_target(cls) -> ProjectTarget:
        return ProjectTarget()
