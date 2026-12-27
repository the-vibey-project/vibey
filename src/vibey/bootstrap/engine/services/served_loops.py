# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Which loop services an install needs (vibey#1029).

One answer for `vibey doctor`, `vibey up`, `vibey supervisor` and `vibey acp`: paidloop when a
paid engine is in `[engines] enabled`, one seat per such engine; sovereignloop, with its declared
models, when a local engine is switched on (ADR-0107 made it opt-in) or when there is no paid
seat. Outside service mode no loop service is needed: engines are subprocesses.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from vibey.bootstrap.engine.models.served_loops_plan import ServedLoopsPlan
from vibey.bootstrap.engine.services.interfaces.served_loops_interface import ServedLoopsInterface
from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.vibey_config import VibeyConfig
from vibey.domain.engine.services.config import Config
from vibey.domain.engine.services.engine import Engine
from vibey.domain.engine.services.env_file_parser import EnvFileParser
from vibey.infrastructure.engine.models.engine_invocation_settings import EngineInvocationSettings
from vibey.infrastructure.engine.models.loop_check import LoopCheck
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.config_loader import ConfigLoader
from vibey.infrastructure.engine.services.local_engine_settings import LocalEngineSettings


class ServedLoops(ServedLoopsInterface):
    """Declared by `interfaces/served_loops_interface.py::ServedLoopsInterface`."""

    def checks(
        self, config: VibeyConfig | None, settings: EngineInvocationSettings, *, local_enabled: bool
    ) -> tuple[LoopCheck, ...]:
        enabled = config.engines.enabled if config is not None else Config.DEFAULT_ENGINES
        paid = {
            d.engine_id.value
            for d in ClaudeloopLocalDescriptors.all_descriptors()
            if Engine.LOOP_BY_TIER[d.tier] is Loop.PAIDLOOP
        }
        paid_seats = tuple(engine for engine in enabled if engine in paid)
        checks: list[LoopCheck] = []
        if local_enabled or not paid_seats:
            loop = Loop.SOVEREIGNLOOP
            models = settings.loop_services.for_loop(loop).effective_models(loop)
            checks.append(LoopCheck(loop_id=loop, seats=models, residency=True))
        if paid_seats:
            checks.append(LoopCheck(loop_id=Loop.PAIDLOOP, seats=paid_seats, residency=False))
        return tuple(checks)

    def plan(self, config_path: Path, environ: Mapping[str, str]) -> ServedLoopsPlan:
        config, error = self._config(config_path, environ)
        settings = EngineInvocationSettings.from_sources(config, environ)
        if settings.mode != "service":
            return ServedLoopsPlan(settings, config_error=error)
        local = LocalEngineSettings.from_toml(config_path, environ=environ).any_enabled
        loops = self.checks(config, settings, local_enabled=local)
        hosted = settings.loop_services.for_loop(Loop.PAIDLOOP).effective_models(Loop.PAIDLOOP)
        unhosted = tuple(
            seat
            for check in loops
            if check.loop_id is Loop.PAIDLOOP
            for seat in check.seats
            if seat not in hosted
        )
        return ServedLoopsPlan(settings, loops, error, unhosted)

    def declared_plan(self, config_path: Path, env_file: Path) -> ServedLoopsPlan:
        """`plan` as a service unit will see it: the environment is the unit's own file, never
        the shell that renders it. A file that cannot be read declares nothing."""
        try:
            declared = EnvFileParser().parse(env_file.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, ValueError):
            declared = {}
        return self.plan(config_path, declared)

    def names(self, config_path: Path, environ: Mapping[str, str]) -> tuple[str, ...]:
        return tuple(check.loop_id.value for check in self.plan(config_path, environ).loops)

    @staticmethod
    def _config(path: Path, environ: Mapping[str, str]) -> tuple[VibeyConfig | None, str | None]:
        """A missing file leaves the environment to decide; an unreadable one is also said."""
        if not path.is_file():
            return None, None
        try:
            return ConfigLoader.load_config_from_path(path, environ), None
        except (OSError, ValueError, ConfigError) as exc:
            return None, str(exc)
