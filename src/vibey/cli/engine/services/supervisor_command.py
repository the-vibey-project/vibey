# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey supervisor`: keep the worker and the delivery bridge running (#1189).

- `vibey supervisor install` renders a launchd agent (macOS) or a systemd user service
  (Linux) for `vibey worker --all-projects` and for `scripts/triaged_delivery.py
  --interval N`, from `[supervisor]` in `vibey.toml`, and prints the operator's own
  command that loads them. This command never loads a unit; `vibey acp` loads its own hub
  and worker units, under `[acp]`'s grant only (ADR-0101). The paths and the writing are
  `infrastructure/supervisor_installer.py`'s, shared with `vibey acp`.
- `vibey supervisor status` asks the service manager whether each one runs.
- `vibey supervisor exec --env-file FILE -- ARGV...` is what every unit runs: it reads
  the declared environment file, then replaces itself with ARGV.
- `vibey doctor` prints one line per service, so a missing supervisor is said out loud.
"""

from __future__ import annotations

import functools
import os
import shutil
import subprocess  # nosec B404 -- fixed argv, never shell=True
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Annotated, Final

import typer

from vibey.bootstrap.engine.services.interfaces.served_loops_interface import ServedLoopsInterface
from vibey.bootstrap.engine.services.served_loops import ServedLoops
from vibey.cli.engine.services.errors import Errors
from vibey.cli.engine.services.interfaces.supervisor_command_interface import (
    SupervisorCommandInterface,
)
from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.supervisor_settings import SupervisorSettings
from vibey.domain.engine.services.env_file_parser import EnvFileParser
from vibey.domain.engine.services.interfaces.env_file_parser_interface import EnvFileParserInterface
from vibey.domain.engine.services.interfaces.supervisor_planner_interface import (
    SupervisorPlannerInterface,
)
from vibey.domain.engine.services.supervisor_planner import SupervisorPlanner
from vibey.infrastructure.engine.models.supervisor_support import SupervisorSupport
from vibey.infrastructure.engine.services.interfaces.supervisor_host_interface import (
    SupervisorHostInterface,
)
from vibey.infrastructure.engine.services.interfaces.supervisor_installer_interface import (
    SupervisorInstallerInterface,
)
from vibey.infrastructure.engine.services.interfaces.supervisor_settings_loader_interface import (
    SupervisorSettingsLoaderInterface,
)
from vibey.infrastructure.engine.services.interfaces.timer_unit_renderer_interface import (
    TimerUnitRendererInterface,
)
from vibey.infrastructure.engine.services.supervisor_host import SupervisorHost
from vibey.infrastructure.engine.services.supervisor_installer import SupervisorInstaller
from vibey.infrastructure.engine.services.supervisor_settings_loader import SupervisorSettingsLoader
from vibey.infrastructure.engine.services.timer_unit_renderer import TimerUnitRenderer


class SupervisorCommand(SupervisorCommandInterface):
    """Renders, reports and launches the supervised services for the command line."""

    EXIT_CONFIG: Final = 78

    """EX_CONFIG: a setting no supervised service could run with, as the storm tools use it."""

    EXIT_NOT_FOUND: Final = 127

    DEFAULT_PLATFORM: Final = (
        SupervisorSupport.LAUNCHD if sys.platform == "darwin" else SupervisorSupport.SYSTEMD
    )

    Execute = Callable[[str, list[str], Mapping[str, str]], object]

    def __init__(
        self,
        *,
        host_factory: Callable[[str], SupervisorHostInterface] | None = None,
        loader: SupervisorSettingsLoaderInterface | None = None,
        planner: SupervisorPlannerInterface | None = None,
        renderer: TimerUnitRendererInterface | None = None,
        parser: EnvFileParserInterface | None = None,
        which: Callable[[str], str | None] | None = None,
        python: str = sys.executable,
        environ: Mapping[str, str] | None = None,
        execute: SupervisorCommand.Execute | None = None,
        root: Path | None = None,
        served: ServedLoopsInterface | None = None,
    ) -> None:
        self._host_factory = host_factory or self._real_host
        self._loader = loader or SupervisorSettingsLoader()
        self._planner = planner or SupervisorPlanner()
        self._renderer = renderer or TimerUnitRenderer()
        self._parser = parser or EnvFileParser()
        self._which = which or shutil.which
        self._python = python
        self._environ = environ
        self._execute = execute or os.execvpe
        self._root = root
        self._served = served or ServedLoops()

    # --- install ----------------------------------------------------------------------

    def install(self, *, platform: str, repo: Path, out: Path | None, config: Path | None) -> int:
        try:
            host = self._host_factory(platform)
        except ValueError as exc:
            typer.echo(str(exc), err=True)
            return Errors.EXIT_USAGE
        installer = self._installer(host)
        repo = repo.expanduser().resolve()
        try:
            settings = self._loader.load(config or repo / "vibey.toml")
            paths = installer.paths(settings, repo)
            settings, unready = self._with_loops(
                settings, config or repo / "vibey.toml", Path(paths.env_file)
            )
            services = self._planner.services(settings, paths)
        except (ValueError, ConfigError) as exc:
            typer.echo(f"vibey supervisor install: {exc}", err=True)
            return SupervisorCommand.EXIT_CONFIG

        Path(paths.log_dir).mkdir(parents=True, exist_ok=True)
        env_file = Path(paths.env_file)
        created = installer.env_file(env_file, SupervisorInstaller.ENV_TEMPLATE)
        if paths.state_env_file and installer.env_file(
            Path(paths.state_env_file), SupervisorInstaller.STATE_ENV_TEMPLATE
        ):
            typer.echo(
                f"environment: {paths.state_env_file} (created from the template: fill it in)"
            )

        target = (out.expanduser().resolve() if out is not None else None) or host.unit_dir()
        try:
            outcomes = installer.write(
                services, settings, out=out, overwrite=True, path_env=self._env().get("PATH", "")
            )
        except ValueError as exc:
            typer.echo(f"vibey supervisor install: {exc}", err=True)
            return SupervisorCommand.EXIT_CONFIG
        failed = False
        for outcome in outcomes:
            if outcome.action == "failed":
                typer.echo(f"vibey supervisor install: {outcome.path}: {outcome.detail}", err=True)
                failed = True
            else:
                typer.echo(f"wrote {outcome.path}")
        if failed:
            return 1

        state = "created from the template: fill it in" if created else "kept as it was"
        typer.echo(f"environment: {env_file} ({state})")
        typer.echo(f"logs: {paths.log_dir}")
        if unready:
            typer.echo(unready)
        if target != host.unit_dir():
            typer.echo(f"note: the service manager reads {host.unit_dir()}, not {target}")
        typer.echo("load them with:")
        for line in host.load_commands(
            [s.label for s in services], [Path(outcome.path) for outcome in outcomes]
        ):
            typer.echo(f"  {line}")
        return 0

    def _with_loops(
        self, settings: SupervisorSettings, config: Path, env_file: Path
    ) -> tuple[SupervisorSettings, str]:
        """The settings with the loop services this install needs (none outside service mode),
        and what those still lack before they can run."""
        plan = self._served.declared_plan(config, env_file)
        names = tuple(check.loop_id.value for check in plan.loops)
        unready = ""
        if names and not plan.settings.amqp_url:
            unready = (
                f"note: the loop services need VIBEY_BUS_AMQP_URL in {env_file} "
                "(engines are invoked as a service)"
            )
        return replace(settings, loops=names), unready

    def _installer(self, host: SupervisorHostInterface) -> SupervisorInstallerInterface:
        return SupervisorInstaller(
            host, self._planner, self._renderer, which=self._which, python=self._python
        )

    # --- status and doctor ------------------------------------------------------------

    def status(self, *, platform: str, config: Path | None) -> int:
        try:
            host = self._host_factory(platform)
            path = config or self._cwd() / "vibey.toml"
            settings = self._supervised(host, self._loader.load(path), path)
        except (ValueError, ConfigError) as exc:
            typer.echo(str(exc), err=True)
            return SupervisorCommand.EXIT_CONFIG
        running = True
        for name, label, unit, state in self._states(host, settings):
            typer.echo(f"{name:<9} {state:<18} {label}  {unit}")
            running = running and state == "running"
        return 0 if running else 1

    def doctor_lines(self) -> tuple[list[str], bool]:
        """One line per supervised service: PASS when it runs, WARN when it is missing
        or stopped -- FAIL instead with `[supervisor] required = true` -- and FAIL when
        `[supervisor]` cannot be read. Never silent about a service nothing restarts."""
        try:
            host = self._host_factory(SupervisorCommand.DEFAULT_PLATFORM)
            path = self._cwd() / "vibey.toml"
            settings = self._supervised(host, self._loader.load(path), path)
        except (ValueError, ConfigError) as exc:
            return [f"FAIL {'supervisor':<20} {exc}"], False
        mark = "FAIL" if settings.required else "WARN"
        lines: list[str] = []
        ok = True
        for name, label, unit, state in self._states(host, settings):
            check = f"supervisor-{name}"
            if state == "running":
                lines.append(f"PASS {check:<20} running ({label})")
                continue
            ok = ok and not settings.required
            if state == "not installed":
                lines.append(
                    f"{mark} {check:<20} not installed: nothing restarts it after a crash or a"
                    f" reboot -- `vibey supervisor install` renders {unit}"
                )
            else:
                lines.append(
                    f"{mark} {check:<20} installed but {state} ({label}) -- see its log"
                    " under [supervisor] log_dir"
                )
        return lines, ok

    def _supervised(
        self, host: SupervisorHostInterface, settings: SupervisorSettings, config: Path
    ) -> SupervisorSettings:
        env_file = Path(settings.env_file or str(host.default_env_file())).expanduser()
        return self._with_loops(settings, config, env_file)[0]

    def _states(
        self, host: SupervisorHostInterface, settings: SupervisorSettings
    ) -> list[tuple[str, str, Path, str]]:
        found: list[tuple[str, str, Path, str]] = []
        for name, label in self._planner.names(settings):
            unit = host.unit_path(label)
            state = host.state(label) if unit.exists() else "not installed"
            found.append((name, label, unit, state))
        return found

    # --- exec -------------------------------------------------------------------------

    def exec_(self, env_file: Path, argv: Sequence[str]) -> int:
        if not argv:
            typer.echo("vibey supervisor exec: nothing to run; give the command after --", err=True)
            return Errors.EXIT_USAGE
        try:
            declared = self._parser.parse(env_file.read_text(encoding="utf-8"))
        except FileNotFoundError:
            typer.echo(
                f"vibey supervisor exec: {env_file} does not exist; `vibey supervisor install`"
                " creates it from a template",
                err=True,
            )
            return SupervisorCommand.EXIT_CONFIG
        except (OSError, ValueError) as exc:
            typer.echo(f"vibey supervisor exec: {env_file}: {exc}", err=True)
            return SupervisorCommand.EXIT_CONFIG
        environment = {**self._env(), **declared}
        try:
            self._execute(argv[0], list(argv), environment)
        except OSError as exc:
            typer.echo(f"vibey supervisor exec: cannot run {argv[0]}: {exc}", err=True)
            return SupervisorCommand.EXIT_NOT_FOUND
        return 0

    # --- the real host ----------------------------------------------------------------

    def _env(self) -> Mapping[str, str]:
        return os.environ if self._environ is None else self._environ

    def _cwd(self) -> Path:
        return self._root if self._root is not None else Path.cwd()

    def _real_host(self, platform: str) -> SupervisorHostInterface:
        return SupervisorHost(
            platform,
            home=Path.home(),
            environ=self._env(),
            uid=os.getuid(),
            run=self.service_manager,
        )

    @staticmethod
    def service_manager(argv: Sequence[str]) -> tuple[int, str]:
        """The service manager, asked: the one real `ServiceRunner` the host is given."""
        done = subprocess.run(  # nosec B603 -- fixed argv from SupervisorHost, never a shell
            list(argv),
            stdin=subprocess.DEVNULL,  # under `vibey acp` stdin is the client's protocol
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        return done.returncode, done.stdout

    @classmethod
    @functools.cache
    def supervisor(cls) -> SupervisorCommand:
        return SupervisorCommand()

    """The command `vibey supervisor` and `vibey doctor` run. Annotated with the interface so
`mypy --strict` checks the class against its declared seam."""

    supervisor_app = typer.Typer(
        help="Keep `vibey worker --all-projects` and the delivery bridge running (#1189)."
    )

    PlatformOption = Annotated[str, typer.Option("--platform", help="launchd or systemd.")]

    ConfigOption = Annotated[
        Path | None, typer.Option("--config", help="vibey.toml with [supervisor]; default ./.")
    ]

    @staticmethod
    @supervisor_app.command("install")
    def install_cmd(
        repo: Annotated[
            Path, typer.Option("--repo", help="The vibey checkout the bridge runs from.")
        ] = Path("."),
        out: Annotated[
            Path | None,
            typer.Option("--out", help="Write the units here instead of the service manager's."),
        ] = None,
        platform: SupervisorCommand.PlatformOption = DEFAULT_PLATFORM,
        config: SupervisorCommand.ConfigOption = None,
    ) -> None:
        """Render the worker's and the delivery bridge's units, and print how to load them."""
        raise typer.Exit(
            SupervisorCommand.supervisor().install(
                platform=platform, repo=repo, out=out, config=config
            )
        )

    @staticmethod
    @supervisor_app.command("status")
    def status_cmd(
        platform: SupervisorCommand.PlatformOption = DEFAULT_PLATFORM,
        config: SupervisorCommand.ConfigOption = None,
    ) -> None:
        """Whether each supervised service is installed and running; exit 1 when one is not."""
        raise typer.Exit(SupervisorCommand.supervisor().status(platform=platform, config=config))

    @staticmethod
    @supervisor_app.command(
        "exec", context_settings={"ignore_unknown_options": True, "allow_extra_args": True}
    )
    def exec_cmd(
        env_file: Annotated[
            Path, typer.Option("--env-file", help="KEY=VALUE lines to start the command with.")
        ],
        argv: Annotated[list[str] | None, typer.Argument(help="The command, after --.")] = None,
    ) -> None:
        """Read the environment file, then replace this process with the command."""
        raise typer.Exit(SupervisorCommand.supervisor().exec_(env_file, argv or []))
