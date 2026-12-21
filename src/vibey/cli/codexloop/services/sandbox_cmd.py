# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import typer

from vibey.bootstrap.codexloop.services.bootstrap import Bootstrap
from vibey.cli.codexloop.services.interfaces.sandbox_cmd_interface import SandboxCmdInterface
from vibey.domain.codexloop.models.configuration_error import ConfigurationError
from vibey.domain.codexloop.models.sandbox_mode import SandboxMode
from vibey.domain.codexloop.models.set_sandbox import SetSandbox


class SandboxCmd(SandboxCmdInterface):
    """``codexloop sandbox`` — enqueue SetSandbox."""

    @staticmethod
    def sandbox_cmd(
        sandbox: str = typer.Argument(..., help="Sandbox mode."),
        run_id: str | None = typer.Option(None, "--run-id", help="Target run id."),
    ) -> None:
        """Queue a sandbox-mode change for the next control boundary."""
        try:
            value = SandboxMode(sandbox)
            path = Bootstrap.enqueue_run_control(SetSandbox(sandbox=value), run_id=run_id)
        except (ConfigurationError, ValueError) as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(2) from exc
        typer.echo(f"queued → {path}")
