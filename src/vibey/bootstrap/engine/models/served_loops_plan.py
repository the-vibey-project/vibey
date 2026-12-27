# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Which loop services an install needs, and why it may not know (vibey#1029)."""

from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.engine.models.engine_invocation_settings import EngineInvocationSettings
from vibey.infrastructure.engine.models.loop_check import LoopCheck


@dataclass(frozen=True, slots=True)
class ServedLoopsPlan:
    """`loops` is empty outside service mode. `config_error` is why `vibey.toml` was not read;
    `unhosted` names enabled paid engines no paidloop seat is declared for."""

    settings: EngineInvocationSettings
    loops: tuple[LoopCheck, ...] = ()
    config_error: str | None = None
    unhosted: tuple[str, ...] = ()
