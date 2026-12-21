# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Callable
from contextlib import suppress
from typing import Any, ClassVar

from textual.app import App, ComposeResult
from textual.binding import BindingType
from textual.containers import Horizontal, Vertical
from textual.widgets import Footer, Header

from vibey.infrastructure.runners.models.tui_meta import TuiMeta
from vibey.tui.engine.models.dashboard_state import DashboardState
from vibey.tui.engine.services.circuits_panel import CircuitsPanel
from vibey.tui.engine.services.interfaces.vibey_dashboard_app_interface import (
    VibeyDashboardAppInterface,
)
from vibey.tui.engine.services.ledger_panel import LedgerPanel
from vibey.tui.engine.services.queue_panel import QueuePanel
from vibey.tui.engine.services.status_panel import StatusPanel
from vibey.tui.engine.services.worktrees_panel import WorktreesPanel


class VibeyDashboardApp(App[None], VibeyDashboardAppInterface, metaclass=TuiMeta):
    TITLE = "vibey supervisor"
    CSS = """
    Screen {
        background: $surface;
    }
    #top-bar {
        height: auto;
        border: solid $accent;
        margin: 1;
        padding: 1;
    }
    #middle-bar {
        height: auto;
        margin: 0 1;
    }
    #queue-panel {
        width: 30%;
        border: solid $secondary;
        padding: 1;
    }
    #circuits-panel {
        width: 35%;
        border: solid $secondary;
        padding: 1;
    }
    #worktrees-panel {
        width: 35%;
        border: solid $secondary;
        padding: 1;
    }
    #ledger-panel {
        height: 1fr;
        border: solid $primary;
        margin: 1;
        padding: 1;
        overflow-y: auto;
    }
    """
    BINDINGS: ClassVar[list[BindingType]] = [
        ("q", "quit", "Quit"),
        ("r", "refresh", "Refresh"),
    ]

    def __init__(
        self,
        *,
        initial_state: DashboardState | None = None,
        state_fetcher: Callable[[], DashboardState | None] | Callable[[], Any] | None = None,
        refresh_interval: float = 1.0,
    ) -> None:
        super().__init__()
        self._current_state = initial_state
        self._state_fetcher = state_fetcher
        self._refresh_interval = refresh_interval

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Vertical():
            yield StatusPanel(id="status-panel")
            with Horizontal(id="middle-bar"):
                yield QueuePanel(id="queue-panel")
                yield CircuitsPanel(id="circuits-panel")
                yield WorktreesPanel(id="worktrees-panel")
            yield LedgerPanel(id="ledger-panel")
        yield Footer()

    def on_mount(self) -> None:
        self._update_all_widgets(self._current_state)
        if self._state_fetcher is not None and self._refresh_interval > 0:
            self.set_interval(self._refresh_interval, self._do_refresh)

    async def _do_refresh(self) -> None:
        if self._state_fetcher is None:
            return
        import inspect

        result = self._state_fetcher()
        if inspect.isawaitable(result):
            new_state: DashboardState | None = await result
        else:
            new_state = result
        if new_state is not None:
            self._current_state = new_state
            self._update_all_widgets(new_state)

    def action_refresh(self) -> None:
        self.run_worker(self._do_refresh())

    def _update_all_widgets(self, state: DashboardState | None) -> None:
        if state is None:
            return
        with suppress(Exception):
            self.query_one("#status-panel", StatusPanel).state = state
            self.query_one("#queue-panel", QueuePanel).state = state
            self.query_one("#circuits-panel", CircuitsPanel).state = state
            self.query_one("#worktrees-panel", WorktreesPanel).state = state
            self.query_one("#ledger-panel", LedgerPanel).state = state
