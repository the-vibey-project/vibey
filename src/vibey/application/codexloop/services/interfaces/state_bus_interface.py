# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Protocol, runtime_checkable

from vibey.application.runners.services.interfaces.state_bus_interface import (
    StateBusInterface as _SharedStateBus,
)


@runtime_checkable
class StateBusInterface(_SharedStateBus, Protocol):
    def subscribe(self, callback: Callable[[str, Mapping[str, object]], None]) -> None: ...
