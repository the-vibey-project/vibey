# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Final

import typer

from vibey.cli.engine.services.interfaces.driver_interface import DriverInterface

if TYPE_CHECKING:
    from vibey.cli.engine.services.driver_command import DriverCommand


class Driver(DriverInterface):
    """`vibey driver`: the driver session's failover and handback (ADR-0070).

    - `vibey driver hook` is the command Claude Code's `StopFailure` hook runs. It reads
      the hook's JSON from stdin; on `rate_limit` or `billing_error` it gates a brief into
      the worktree and starts the sovereign engine at ULTRA. Claude Code ignores this
      hook's exit code (code.claude.com/docs/en/hooks#stopfailure), so the outcome is
      printed as JSON and recorded in the driver's ledger.
    - `vibey driver probe` is what the timer runs: when a probe is due it asks the paid
      model for one word, records the answer, and only on a recorded success hands the
      work back to the same session with `claude -p --resume <session-id>`.
    - `vibey driver status`, `vibey driver timer` and `vibey driver hook-config` show the
      state, write the timer's units, and print the hook's settings block.
    """

    HOOK_EVENT: Final = "StopFailure"

    PARKED_EXIT: Final = 3

    driver_app = typer.Typer(help="The driver session's failover and handback (ADR-0070).")

    @classmethod
    @functools.cache
    def _command(cls) -> DriverCommand:
        from vibey.cli.engine.services.driver_command import DriverCommand

        return DriverCommand()

    ConfigOption = Annotated[
        Path | None, typer.Option("--config", help="vibey.toml with [failover]; default <cwd>.")
    ]

    CwdOption = Annotated[Path, typer.Option("--cwd", help="The worktree the driver steers.")]

    @staticmethod
    @driver_app.command("hook")
    def hook_cmd(config: Driver.ConfigOption = None) -> None:
        """Run by Claude Code's StopFailure hook; reads the hook's JSON on stdin."""
        raise typer.Exit(Driver._command().hook(sys.stdin, config))

    @staticmethod
    @driver_app.command("probe")
    def probe_cmd(cwd: Driver.CwdOption = Path("."), config: Driver.ConfigOption = None) -> None:
        """Probe the paid model when due; hand back only after a recorded success."""
        raise typer.Exit(Driver._command().probe(cwd, config))

    @staticmethod
    @driver_app.command("status")
    def status_cmd(cwd: Driver.CwdOption = Path("."), config: Driver.ConfigOption = None) -> None:
        """The driver's failover state, read from its ledger."""
        raise typer.Exit(Driver._command().status(cwd, config))

    @staticmethod
    @driver_app.command("timer")
    def timer_cmd(
        out: Annotated[Path, typer.Option("--out", help="Directory to write the units to.")],
        platform: Annotated[str, typer.Option("--platform", help="launchd or systemd.")] = (
            "launchd" if sys.platform == "darwin" else "systemd"
        ),
        cwd: Driver.CwdOption = Path("."),
        config: Driver.ConfigOption = None,
    ) -> None:
        """Write the probe's launchd agent or systemd user timer."""
        raise typer.Exit(Driver._command().timer(cwd, platform, out, config))

    @staticmethod
    @driver_app.command("hook-config")
    def hook_config_cmd() -> None:
        """Print the settings.json block that runs `vibey driver hook` on StopFailure."""
        raise typer.Exit(Driver._command().hook_config())
