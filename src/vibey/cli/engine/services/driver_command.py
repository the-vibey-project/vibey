# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json
import shutil
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from typing import TextIO

import typer

from vibey.application.engine.contracts.driver_outcome import DriverOutcome
from vibey.application.engine.contracts.driver_signal import DriverSignal
from vibey.application.engine.services.driver_failover_service import DriverFailoverService
from vibey.application.engine.services.interfaces.driver_failover_service_interface import (
    DriverFailoverServiceInterface,
)
from vibey.cli.engine.services._utc_clock import _UtcClock
from vibey.cli.engine.services.interfaces.driver_command_interface import DriverCommandInterface
from vibey.domain.engine.models.failover_settings import FailoverSettings
from vibey.domain.engine.services.failover_status import FailoverStatus
from vibey.infrastructure.engine.repositories.jsonl_driver_ledger import JsonlDriverLedger
from vibey.infrastructure.engine.services.failover_settings_loader import FailoverSettingsLoader
from vibey.infrastructure.engine.services.local_driver_workspace import LocalDriverWorkspace
from vibey.infrastructure.engine.services.subprocess_port import SubprocessPort
from vibey.infrastructure.engine.services.timer_unit_renderer import TimerUnitRenderer


class DriverCommand(DriverCommandInterface):
    """Builds the one driver service for a worktree and prints what it did."""

    def __init__(
        self,
        *,
        make_service: Callable[[Path, FailoverSettings], DriverFailoverServiceInterface]
        | None = None,
        loader: FailoverSettingsLoader | None = None,
        units: TimerUnitRenderer | None = None,
        which: Callable[[str], str | None] = shutil.which,
    ) -> None:
        self._make_service = make_service or self._default_service
        self._loader = loader or FailoverSettingsLoader()
        self._units = units or TimerUnitRenderer()
        self._which = which

    def hook(self, stdin: TextIO, config: Path | None) -> int:
        from vibey.cli.engine.services.driver import Driver

        try:
            body = json.loads(stdin.read() or "{}")
        except ValueError:
            typer.echo(json.dumps({"result": "ignored", "detail": "stdin is not JSON"}))
            return 0
        if not isinstance(body, dict) or body.get("hook_event_name") != Driver.HOOK_EVENT:
            typer.echo(json.dumps({"result": "ignored", "detail": "not a StopFailure hook"}))
            return 0
        cwd = Path(str(body.get("cwd") or ".")).resolve()
        signal = DriverSignal(
            session_id=str(body.get("session_id", "")),
            transcript_path=str(body.get("transcript_path", "")),
            cwd=str(cwd),
            error=str(body.get("error", "")),
            detail=str(body.get("error_details") or ""),
            last_message=str(body.get("last_assistant_message") or ""),
        )
        outcome = self._service(cwd, config).fail_over(signal)
        return self._print(outcome)

    def probe(self, cwd: Path, config: Path | None) -> int:
        cwd = cwd.resolve()
        return self._print(self._service(cwd, config).probe(str(cwd)))

    def status(self, cwd: Path, config: Path | None) -> int:
        cwd = cwd.resolve()
        state = self._service(cwd, config).status()
        typer.echo(json.dumps(self._status(state), sort_keys=True))
        return 0

    def timer(self, cwd: Path, platform: str, out: Path, config: Path | None) -> int:
        cwd = cwd.resolve()
        settings = self._settings(cwd, config)
        vibey = self._which("vibey") or "vibey"
        argv = [vibey, "driver", "probe", "--cwd", str(cwd)]
        seconds = int(settings.probe_interval.total_seconds())
        label = self._units.label(str(cwd))
        out.mkdir(parents=True, exist_ok=True)
        if platform == "launchd":
            plist = out / f"{label}.plist"
            plist.write_text(
                self._units.launchd(argv=argv, cwd=str(cwd), interval_seconds=seconds),
                encoding="utf-8",
            )
            typer.echo(f"wrote {plist}\nload it with: launchctl load -w {plist}")
            return 0
        if platform == "systemd":
            service, timer = self._units.systemd(argv=argv, cwd=str(cwd), interval_seconds=seconds)
            (out / f"{label}.service").write_text(service, encoding="utf-8")
            (out / f"{label}.timer").write_text(timer, encoding="utf-8")
            typer.echo(
                f"wrote {out / label}.service and .timer\n"
                f"enable it with: systemctl --user daemon-reload && "
                f"systemctl --user enable --now {label}.timer"
            )
            return 0
        typer.echo(f"unknown platform {platform!r}: use launchd or systemd", err=True)
        return 2

    def hook_config(self) -> int:
        """No matcher: every StopFailure reaches the hook, and the classifier ignores
        each error type that is not a capacity rejection."""
        from vibey.cli.engine.services.driver import Driver

        block = {
            "hooks": {
                Driver.HOOK_EVENT: [
                    {"hooks": [{"type": "command", "command": "vibey driver hook"}]}
                ]
            }
        }
        typer.echo(json.dumps(block, indent=2))
        return 0

    def _service(self, cwd: Path, config: Path | None) -> DriverFailoverServiceInterface:
        return self._make_service(cwd, self._settings(cwd, config))

    def _settings(self, cwd: Path, config: Path | None) -> FailoverSettings:
        return self._loader.load(config or cwd / "vibey.toml")

    @staticmethod
    def _default_service(cwd: Path, settings: FailoverSettings) -> DriverFailoverServiceInterface:
        return DriverFailoverService(
            settings=settings,
            workspace=LocalDriverWorkspace(),
            ledger=JsonlDriverLedger(cwd / LocalDriverWorkspace.DRIVER_DIR / "ledger.jsonl"),
            processes=SubprocessPort(),
            clock=_UtcClock(),
        )

    def _print(self, outcome: DriverOutcome) -> int:
        from vibey.cli.engine.services.driver import Driver

        body: dict[str, object] = {
            "result": outcome.result,
            "detail": outcome.detail,
            "brief_path": outcome.brief_path,
        }
        if outcome.status is not None:
            body["status"] = self._status(outcome.status)
        typer.echo(json.dumps(body, sort_keys=True))
        return Driver.PARKED_EXIT if outcome.result == "parked" else 0

    @staticmethod
    def _status(state: FailoverStatus) -> dict[str, object]:
        def record(rec: object) -> object:
            if rec is None:
                return None
            data = asdict(rec)  # type: ignore[call-overload]
            data["kind"] = str(data["kind"])
            data["at"] = data["at"].isoformat()
            return data

        return {
            "active": state.active,
            "may_hand_back": state.may_hand_back,
            "failover": record(state.failover),
            "probe_ok": record(state.probe_ok),
        }
