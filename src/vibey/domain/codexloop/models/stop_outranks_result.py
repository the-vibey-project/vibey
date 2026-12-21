# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from vibey.domain.codexloop.models.wind_down_command import WindDownCommand

if TYPE_CHECKING:
    from vibey.domain.codexloop.services.control_support import ControlSupport


@dataclass(frozen=True, slots=True)
class StopOutranksResult:
    """Result of stop_outranks: commands to execute and any held wind-down."""

    commands: Sequence[ControlSupport.ControlCommand]
    held_wind_down: WindDownCommand | None
