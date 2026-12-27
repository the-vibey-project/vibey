# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract of `ServedLoops` (vibey#1029). Interfaces declare; they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.bootstrap.engine.models.served_loops_plan import ServedLoopsPlan
    from vibey.domain.engine.models.vibey_config import VibeyConfig
    from vibey.infrastructure.engine.models.engine_invocation_settings import (
        EngineInvocationSettings,
    )
    from vibey.infrastructure.engine.models.loop_check import LoopCheck


@runtime_checkable
class ServedLoopsInterface(Protocol):
    def checks(
        self, config: VibeyConfig | None, settings: EngineInvocationSettings, *, local_enabled: bool
    ) -> tuple[LoopCheck, ...]:
        """The loops this configuration has work for, with the seats each must hold."""
        ...

    def plan(self, config_path: Path, environ: Mapping[str, str]) -> ServedLoopsPlan:
        """The loops to serve: none unless engines are invoked as a service."""
        ...

    def declared_plan(self, config_path: Path, env_file: Path) -> ServedLoopsPlan:
        """`plan` with the environment a supervised unit reads from `env_file`."""
        ...

    def names(self, config_path: Path, environ: Mapping[str, str]) -> tuple[str, ...]:
        """The names of `plan`'s loops."""
        ...
