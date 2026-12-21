# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from uuid import UUID

import typer

from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.cli.engine.services.interfaces.abandon_command_interface import AbandonCommandInterface
from vibey.cli.engine.services.interfaces.abandon_presenter_interface import (
    AbandonPresenterInterface,
)
from vibey.domain.engine.models.invalid_abandonment import InvalidAbandonment
from vibey.domain.engine.services.abandonment import Abandonment
from vibey.domain.engine.services.interfaces.abandonment_policy_interface import (
    AbandonmentPolicyInterface,
)


class AbandonCommand(AbandonCommandInterface):
    """Checks what it can before touching the database, opens the app, asks the one
    abandonment service, prints."""

    def __init__(
        self,
        *,
        presenter: AbandonPresenterInterface | None = None,
        policy: AbandonmentPolicyInterface = Abandonment.abandonment_policy(),
        open_app: Callable[
            [], AbstractAsyncContextManager[AppResources]
        ] = BootstrapSupport.build_app,
    ) -> None:
        from vibey.cli.engine.services.abandon import Abandon

        if presenter is None:
            presenter = Abandon.abandon_presenter()
        self._presenter = presenter
        self._policy = policy
        self._open_app = open_app

    async def run(
        self,
        project_id: UUID,
        *,
        reason: str,
        by: str | None,
        as_json: bool,
        dry_run: bool,
    ) -> None:
        self._usage(lambda: self._policy.reason(reason), "--reason")
        self._usage(lambda: self._policy.actor(by, account=""), "--by")
        async with self._open_app() as resources:
            # The resolution and exit code every project-scoped command gives for an id
            # that names nothing (`vibey budget`, `vibey cost`): exit 1, said plainly.
            if await resources.projects.get(project_id) is None:
                typer.echo(f"unknown project {project_id}")
                raise typer.Exit(1)
            service = resources.project_abandonment
            act = service.preview if dry_run else service.abandon
            report = await act(project_id, reason=reason, by=by)
        typer.echo(
            self._presenter.report_json(report, dry_run=dry_run)
            if as_json
            else "\n".join(self._presenter.report(report, dry_run=dry_run))
        )

    @staticmethod
    def _usage(check: Callable[[], object], hint: str) -> None:
        """A request vibey would refuse is a usage error (exit 2), found before anything
        is opened, rather than a refusal (exit 3) found after."""
        try:
            check()
        except InvalidAbandonment as exc:
            raise typer.BadParameter(str(exc), param_hint=hint) from exc
