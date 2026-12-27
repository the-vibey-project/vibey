# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Sequence

from vibey.application.runners.services.interfaces.run_control_interface import RunControlInterface
from vibey.domain.codexloop.services.control_support import ControlSupport
from vibey.infrastructure.codexloop.services.interfaces.composite_run_control_interface import (
    CompositeRunControlInterface,
)


class CompositeRunControl(CompositeRunControlInterface):
    """Merge polls from several RunControl adapters (drain + inbox)."""

    def __init__(self, *controls: RunControlInterface[ControlSupport.ControlCommand]) -> None:
        self._controls = controls

    def poll(self) -> Sequence[ControlSupport.ControlCommand]:
        commands: list[ControlSupport.ControlCommand] = []
        for control in self._controls:
            commands.extend(control.poll())
        return commands
