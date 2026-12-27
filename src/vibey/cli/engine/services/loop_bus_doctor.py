# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The `loop-bus` lines `vibey doctor` and `vibey acp`'s doctor step print (vibey#892).

Only when the bus is in use -- the queue backend is `rabbitmq`, or engines are invoked as a
`service` -- and otherwise silent, building and dialling nothing. The lines are the loop
doctor's, in doctor's `MARK name detail` grammar:

    PASS loop-bus            broker: ok amqp://guest:***@localhost:5672/
    FAIL loop-bus            loop sovereignloop: no router answered within 10s; ...

`./vibey.toml` is read as the local-engine switches are: a missing or broken file leaves the
environment to decide.
"""

from __future__ import annotations

import functools
import os
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Final

from vibey.bootstrap.engine.services.interfaces.loop_doctor_composition_interface import (
    LoopDoctorCompositionInterface,
)
from vibey.bootstrap.engine.services.loop_doctor_composition import LoopDoctorComposition
from vibey.cli.engine.services.interfaces.loop_bus_doctor_interface import (
    LoopBusDoctorInterface,
)
from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.vibey_config import VibeyConfig
from vibey.infrastructure.engine.models.engine_invocation_settings import EngineInvocationSettings
from vibey.infrastructure.engine.services.config_loader import ConfigLoader
from vibey.infrastructure.engine.services.local_engine_settings import LocalEngineSettings


class LoopBusDoctor(LoopBusDoctorInterface):
    """Declared by `interfaces/loop_bus_doctor_interface.py::LoopBusDoctorInterface`."""

    NAME: Final = "loop-bus"

    _WIDTH: Final = 20

    def __init__(
        self,
        *,
        environ: Callable[[], Mapping[str, str]] = lambda: os.environ,
        config_path: Callable[[], Path] = lambda: Path.cwd() / "vibey.toml",
        composition: LoopDoctorCompositionInterface | None = None,
    ) -> None:
        self._environ = environ
        self._config_path = config_path
        self._composition = composition

    async def doctor_lines(self) -> tuple[list[str], bool]:
        try:
            return await self._lines()
        except Exception as exc:  # noqa: BLE001 - a health check reports, it does not crash
            return [self._line("FAIL", f"could not check: {exc}")], False

    async def _lines(self) -> tuple[list[str], bool]:
        environ = self._environ()
        path = self._config_path()
        config = self._config(path, environ)
        queued = config.queue.backend if config is not None else "postgres"
        backend = environ.get("VIBEY_QUEUE_BACKEND") or queued
        mode = EngineInvocationSettings.from_sources(config, environ).mode
        if backend != "rabbitmq" and mode != "service":
            return [], True
        local = LocalEngineSettings.from_toml(path, environ=environ).any_enabled
        composition = self._composition or LoopDoctorComposition()
        doctor = composition.build(config, environ, local_enabled=local)
        if doctor is None:
            return self._no_url(backend == "rabbitmq", mode == "service"), False
        report = await doctor.check()
        return [
            self._line("FAIL" if line in report.failed else "PASS", line) for line in report.lines
        ], report.ok

    def _no_url(self, queued: bool, served: bool) -> list[str]:
        """The one way in, and each setting that would take the bus out of use. The indented
        lines continue the first finding."""
        lines = [
            self._line("FAIL", "the bus is in use and no AMQP URL is configured. Either:"),
            "  export VIBEY_BUS_AMQP_URL=amqp://USER:PASS@HOST:5672/",
            "  or stop using the bus:",
        ]
        if queued:
            lines.append("  export VIBEY_QUEUE_BACKEND=postgres")
        if served:
            lines.append("  export VIBEY_ENGINE_INVOCATION=subprocess")
        return lines

    @staticmethod
    def _config(path: Path, environ: Mapping[str, str]) -> VibeyConfig | None:
        try:
            return ConfigLoader.load_config_from_path(path, environ)
        except (OSError, ValueError, ConfigError):
            return None

    @staticmethod
    def _line(mark: str, detail: str) -> str:
        return f"{mark} {LoopBusDoctor.NAME:<{LoopBusDoctor._WIDTH}} {detail}"

    @classmethod
    @functools.cache
    def loop_bus_doctor(cls) -> LoopBusDoctor:
        """The one section, as `vibey doctor` and `vibey acp` run it."""
        return LoopBusDoctor()
