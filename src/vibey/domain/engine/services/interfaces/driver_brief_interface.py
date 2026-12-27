# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DriverBrief` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.driver_brief_renderer_interface import (
        DriverBriefRendererInterface,
    )
    from vibey.domain.engine.services.interfaces.driver_gate_interface import DriverGateInterface


@runtime_checkable
class DriverBriefInterface(Protocol):
    @classmethod
    def driver_gate(cls) -> DriverGateInterface: ...

    @classmethod
    def driver_brief_renderer(cls) -> DriverBriefRendererInterface: ...
