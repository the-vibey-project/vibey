# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path

import typer

from vibey.cli.codexloop.services.codexloop_composition import CodexloopComposition
from vibey.cli.codexloop.services.interfaces.codexloop_doctor_interface import (
    CodexloopDoctorInterface,
)


class CodexloopDoctor(CodexloopDoctorInterface):
    """``codexloop doctor`` — pre-flight environment checks."""

    @staticmethod
    def doctor(
        ctx: typer.Context,
        cwd: Path | None = typer.Option(None, "--cwd", help="Working directory to check."),
    ) -> None:
        """Report auth mode, probe strategies, and other pre-flight gates."""
        composition = CodexloopComposition.current(ctx)
        report = composition.run_doctor_checks(cwd=cwd)
        typer.echo(f"auth_mode: {report.auth_mode}")
        strategies = ", ".join(
            f"{name}={'live' if live else 'unavailable'}"
            for name, live in report.probe_strategies.items()
        )
        typer.echo(f"probe_strategies: {strategies}")
        for check in report.checks:
            mark = "ok" if check.passed else "FAIL"
            typer.echo(f"[{mark}] {check.name}: {check.detail}")
        if not report.all_passed:
            raise typer.Exit(1)
