# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Any

from vibey.application.claudeloop.services.interfaces.null_state_bus_interface import (
    NullStateBusInterface,
)


class _NullStateBus(NullStateBusInterface):
    def publish(self, event_type: str, state: dict[str, Any]) -> None:
        del event_type, state
