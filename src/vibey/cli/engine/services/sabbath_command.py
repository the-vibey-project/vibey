# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import os
from collections.abc import Callable, Mapping
from pathlib import Path

import typer

from vibey.cli.engine.services._ignoring_gate import _IgnoringGate
from vibey.cli.engine.services.interfaces.sabbath_command_interface import SabbathCommandInterface
from vibey.infrastructure.engine.services.host_sabbath_gate import HostSabbathGate
from vibey.infrastructure.engine.services.interfaces.host_sabbath_gate_interface import (
    HostSabbathGateInterface,
)


class SabbathCommand(SabbathCommandInterface):
    """Reads the host's Sabbath from `./vibey.toml` and answers for the command line."""

    def __init__(
        self,
        gate_factory: Callable[[], HostSabbathGateInterface] | None = None,
        *,
        root: Path | None = None,
        environ: Mapping[str, str] | None = None,
    ) -> None:
        self._factory = gate_factory
        self._root = root
        self._environ = environ

    def _host_gate(self) -> HostSabbathGateInterface:
        if self._factory is not None:
            return self._factory()
        root = self._root if self._root is not None else Path.cwd()
        return HostSabbathGate.from_toml(
            root / "vibey.toml",
            home=Path.home(),
            environ=os.environ if self._environ is None else self._environ,
        )

    def gate(self, *, ignore: bool = False) -> HostSabbathGateInterface:
        """The host's gate; with `ignore`, one that never holds -- the operator's explicit,
        per-command `--ignore-sabbath`, never a stored setting."""
        gate = self._host_gate()
        return _IgnoringGate(gate) if ignore else gate

    def decline_if_resting(self, command: str, *, ignore: bool = False) -> None:
        """Exit 75 with the reason when 8.i holds; return when the command may run.

        With `ignore` the command runs anyway, and says so on stderr -- naming the window
        it is running through -- so a run that kept no Sabbath is never a silent one."""
        from vibey.cli.engine.services.sabbath import Sabbath

        held = self._host_gate().hold()
        if held is None:
            return
        if ignore:
            typer.echo(
                f"vibey {command}: --ignore-sabbath given; running through the Sabbath window"
                f" that would rest until {held.resumes.isoformat()} ({held.basis}).",
                err=True,
            )
            return
        typer.echo(
            f"vibey {command}: resting for the Sabbath (sub-doctrine 8.i) until"
            f" {held.resumes.isoformat()} ({held.basis}). Nothing was changed; run it again"
            " after the window closes."
        )
        raise typer.Exit(Sabbath.EXIT_RESTING)

    def status(self) -> list[str]:
        return self.gate().describe()

    def doctor_lines(self) -> tuple[list[str], bool]:
        """What `vibey doctor` prints, and whether the host's location was resolved. An
        unresolved host is a loud failure, never a silent pass: the window then runs on
        the declared fallback times."""
        gate = self.gate()
        lines = [f"sabbath  {line}" for line in gate.describe()]
        if gate.location_resolved():
            return lines, True
        lines.append(
            "sabbath  FAIL: no location source answered -- set [sabbath] latitude/longitude"
            " in this machine's vibey.toml (never committed), or install CoreLocationCLI"
            " (macOS) / GeoClue (Linux)"
        )
        return lines, False
