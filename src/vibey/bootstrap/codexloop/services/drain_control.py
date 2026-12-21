# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Sequence

from vibey.bootstrap.codexloop.services.interfaces.drain_control_interface import (
    DrainControlInterface,
)
from vibey.domain.codexloop.models.stop import Stop
from vibey.domain.codexloop.services.control_support import ControlSupport


class DrainControl(DrainControlInterface):
    """RunControl that surfaces SIGINT/SIGTERM as a domain ``Stop``."""

    def __init__(self) -> None:
        self._stop = False

    def request_stop(self) -> None:
        self._stop = True

    def poll(self) -> Sequence[ControlSupport.ControlCommand]:
        if not self._stop:
            return []
        self._stop = False
        return [Stop()]
