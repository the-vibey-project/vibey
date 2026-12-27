# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.application.claudeloop.services.interfaces.null_run_control_interface import (
    NullRunControlInterface,
)
from vibey.domain.claudeloop.services.control import Control


class _NullRunControl(NullRunControlInterface):
    def poll(self) -> list[Control.ControlCommand]:
        return []
