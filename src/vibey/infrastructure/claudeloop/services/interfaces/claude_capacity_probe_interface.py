# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.claudeloop.services.interfaces.capacity_probe_interface import (
    CapacityProbeInterface,
)


@runtime_checkable
class ClaudeCapacityProbeInterface(CapacityProbeInterface, Protocol):
    def set_model(self, model: str | None) -> None: ...
