# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import typer

from vibey.cli.codexloop.services.codexloop_composition import CodexloopComposition
from vibey.cli.codexloop.services.interfaces.approval_cmd_interface import ApprovalCmdInterface
from vibey.domain.codexloop.models.approval_policy import ApprovalPolicy
from vibey.domain.codexloop.models.configuration_error import ConfigurationError
from vibey.domain.codexloop.models.set_approval import SetApproval


class ApprovalCmd(ApprovalCmdInterface):
    """``codexloop approval`` — enqueue SetApproval."""

    @staticmethod
    def approval_cmd(
        ctx: typer.Context,
        policy: str = typer.Argument(..., help="Approval policy."),
        run_id: str | None = typer.Option(None, "--run-id", help="Target run id."),
    ) -> None:
        """Queue an approval-policy change for the next control boundary."""
        composition = CodexloopComposition.current(ctx)
        try:
            value = ApprovalPolicy(policy)
            path = composition.enqueue_run_control(SetApproval(policy=value), run_id=run_id)
        except (ConfigurationError, ValueError) as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(2) from exc
        typer.echo(f"queued → {path}")
