# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json
import sys
import time
from collections.abc import Callable, Sequence
from functools import partial
from pathlib import Path
from typing import NoReturn

import typer

from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.cli.engine.services.hub_starting import HubStarting
from vibey.cli.engine.services.interfaces.hub_engine_command_interface import (
    HubEngineCommandInterface,
)
from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.vibey_version import VibeyVersion
from vibey.domain.engine.services.hub_target_policy import HubTargetPolicy
from vibey.infrastructure.engine.controllers.engine_app import EngineApp
from vibey.infrastructure.engine.controllers.hub_processes import HubProcesses
from vibey.infrastructure.engine.controllers.serve_lock import ServeLock
from vibey.infrastructure.engine.controllers.settings_support import SettingsSupport
from vibey.infrastructure.engine.models.hub_settings import HubSettings
from vibey.infrastructure.engine.models.local_token import LocalToken
from vibey.infrastructure.engine.models.serving_record import ServingRecord
from vibey.infrastructure.engine.models.tls import Tls
from vibey.infrastructure.engine.repositories.local_token_store import LocalTokenStore
from vibey.infrastructure.engine.services.interfaces.hub_processes_interface import (
    HubProcessesInterface,
)
from vibey.infrastructure.engine.services.interfaces.hub_settings_loader_interface import (
    HubSettingsLoaderInterface,
)


class HubEngineCommand(HubEngineCommandInterface):
    """Starts, stops and reports the hub.

    Declared by `interfaces/hub_engine_interface.py::HubEngineCommandInterface`."""

    def __init__(
        self,
        *,
        settings: HubSettingsLoaderInterface = SettingsSupport.hub_settings(),
        config_path: Callable[[], Path] = lambda: BootstrapSupport.acp_user_config(),
        processes: HubProcessesInterface = HubProcesses.hub_processes(),
        argv: Sequence[str] = (
            sys.executable,
            "-c",
            "from vibey.cli.engine.controllers.main import Main; Main.run(['serve'])",
        ),
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        holder: Callable[[Path], int | None] = lambda state: ServeLock(state).held_by(),
    ) -> None:
        self._holder = holder
        self._settings = settings
        self._config_path = config_path
        self._processes = processes
        self._argv = argv
        self._sleep = sleep
        self._clock = clock

    def status(self, as_json: bool = False) -> None:
        from vibey.cli.engine.services.hub_engine import HubEngine

        if as_json:
            self._status_json()
            return
        running = self._running(self._load())
        if isinstance(running, HubStarting):
            typer.echo(f"{running.describe()}; it is not ready yet")
            raise typer.Exit(HubEngine.EXIT_NOT_RUNNING)
        if running is None:
            raise typer.Exit(HubEngine.EXIT_NOT_RUNNING)
        typer.echo(self._describe(running))

    def _status_json(self) -> None:
        """The status a program reads: one JSON object on stdout and nothing else, so what a
        person is told (a stale record, say) goes to stderr. The keys are the same in every
        state. It names the agent token's file and never reads it."""
        from vibey.cli.engine.services.hub_engine import HubEngine

        settings = self._load()
        running = self._running(settings, report=partial(typer.echo, err=True))
        record = running if isinstance(running, ServingRecord) else None
        state = "running" if record else "starting" if running else "stopped"
        url = certificate = None
        if record is not None:
            # The fixed literal the record's host maps to, never the name it recorded; None for
            # a hub this computer cannot be sure is its own loopback.
            address = HubTargetPolicy.hub_targets().loopback_address(record.host)
            if address is not None:
                url = self._origin(address, record)
            if record.tls:
                certificate = str((settings.state_dir / Tls.CERT_FILE).absolute())
        typer.echo(
            json.dumps(
                {
                    "state": state,
                    "url": url,
                    "pid": (running.pid or None) if running else None,
                    "api_version": EngineApp.HUB_API_VERSION,
                    "engine_version": VibeyVersion.CURRENT,
                    "certificate": certificate,
                    "agent_token_file": str(
                        (settings.state_dir / LocalToken.AGENT_TOKEN_FILE).absolute()
                    ),
                }
            )
        )
        if record is None:
            raise typer.Exit(HubEngine.EXIT_NOT_RUNNING)

    def start(self, timeout: float) -> None:
        from vibey.cli.engine.services.hub_engine import HubEngine

        settings = self._load()
        running = self._running(settings)
        if isinstance(running, ServingRecord):
            typer.echo(f"hub already running: {self._describe(running)}")
            return
        if isinstance(running, HubStarting):
            # Another start launched it: wait for that hub, never launch a second.
            typer.echo(f"{running.describe()}; waiting for it")
            pid = running.pid
        else:
            # In your configuration folder: the hub reads the `[hub]` this command just read.
            pid = self._processes.spawn(
                self._argv, settings.state_dir / HubEngine.LOG_FILE, cwd=self._config_path().parent
            )
        # Waiting on a starting hub that had written no pid yet: its lock is all there is to
        # watch until it writes one (SP-ACP Task 11b, review N-3).
        unwritten = pid == 0
        deadline = self._clock() + timeout
        while self._clock() < deadline:
            running = self._running(settings, quiet=True)
            if isinstance(running, ServingRecord):
                note = "" if running.pid == pid else " (another process won the start)"
                typer.echo(f"hub started: {self._describe(running)}{note}")
                return
            if unwritten and not pid:
                holder = self._holder(settings.state_dir)
                if holder is None:
                    self._exited(settings)  # its lock dropped: the hub it named is gone
                pid = holder or 0  # 0 while the holder has still not written its pid
            if pid and not self._processes.alive(pid):
                self._exited(settings)
            self._sleep(HubEngine.POLL_SECONDS)
        still = f"pid {pid} is still starting" if pid else "the hub is still starting"
        typer.echo(
            f"the hub did not come up within {timeout:g}s ({still}); "
            f"see {settings.state_dir / HubEngine.LOG_FILE}",
            err=True,
        )
        raise typer.Exit(1)

    @staticmethod
    def _exited(settings: HubSettings) -> NoReturn:
        from vibey.cli.engine.services.hub_engine import HubEngine

        typer.echo(
            f"the hub exited before it was ready; see {settings.state_dir / HubEngine.LOG_FILE}",
            err=True,
        )
        raise typer.Exit(1)

    def stop(self, timeout: float) -> None:
        from vibey.cli.engine.services.hub_engine import HubEngine

        settings = self._load()
        running = self._running(settings)
        if isinstance(running, HubStarting):
            typer.echo(
                f"{running.describe()} and has not written its record yet, so nothing was "
                "signalled; run `vibey hub stop` again once it is up",
                err=True,
            )
            raise typer.Exit(1)
        if running is None:
            typer.echo("hub is not running")
            return
        self._processes.terminate(running.pid)
        deadline = self._clock() + timeout
        while self._clock() < deadline:
            if not self._processes.alive(running.pid):
                typer.echo(f"hub stopped (pid {running.pid})")
                return
            self._sleep(HubEngine.POLL_SECONDS)
        typer.echo(
            f"the hub (pid {running.pid}) has not stopped within {timeout:g}s; it was asked to "
            "stop and is not being forced",
            err=True,
        )
        raise typer.Exit(1)

    def _load(self) -> HubSettings:
        try:
            return self._settings.load(self._config_path())
        except ConfigError as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(2) from exc

    def _running(
        self,
        settings: HubSettings,
        *,
        quiet: bool = False,
        report: Callable[[str], None] = typer.echo,
    ) -> ServingRecord | HubStarting | None:
        """The hub's record when the process holding the hub's lock is the one it names; None,
        saying why unless `quiet`, when there is no record, it is malformed, or no process holds
        the lock (stale). `HubStarting` when the lock's holder has not yet replaced an earlier
        hub's record: it has written no pid yet, or the record's pid is no longer alive. A lock
        held by another process while the record's pid lives is refused (exit 1) unless
        `quiet`. `report` says why a hub does not run."""
        try:
            record = LocalTokenStore(settings.state_dir).serving()
        except ValueError as exc:
            if not quiet:
                typer.echo(f"hub record unreadable: {exc}", err=True)
            return None
        if record is None:
            if not quiet:
                report("hub is not running")
            return None
        holder = self._holder(settings.state_dir)
        if holder is None:
            if not quiet:
                report(f"hub is not running (stale record from pid {record.pid})")
            return None
        if holder != record.pid:
            if holder == 0 or not self._processes.alive(record.pid):
                return HubStarting(holder)
            if quiet:
                return None  # a hub starting now holds the lock before it writes its record
            typer.echo(
                f"the hub's lock is held by pid {holder}, but its record names pid {record.pid}: "
                "the two disagree, so nothing was signalled or trusted",
                err=True,
            )
            raise typer.Exit(1)
        return record

    @staticmethod
    def _describe(record: ServingRecord) -> str:
        return f"{HubEngineCommand._origin(record.host, record)}/api/v1 (pid {record.pid})"

    @staticmethod
    def _origin(host: str, record: ServingRecord) -> str:
        """The scheme, `host` and the record's port; an IPv6 literal is bracketed."""
        host = f"[{host}]" if ":" in host else host
        scheme = "https" if record.tls else "http"
        return f"{scheme}://{host}:{record.port}"
