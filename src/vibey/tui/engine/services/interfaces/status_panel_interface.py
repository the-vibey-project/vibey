# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.tui.engine.models.dashboard_state import DashboardState


@runtime_checkable
class StatusPanelInterface(Protocol):
    state: DashboardState | None

    def watch_state(self, state: DashboardState | None) -> None: ...
