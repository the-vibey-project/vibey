# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from textual.reactive import reactive
from textual.widgets import Static

from vibey.infrastructure.runners.models.tui_meta import TuiMeta
from vibey.tui.engine.controllers.dashboard import Dashboard
from vibey.tui.engine.models.dashboard_state import DashboardState
from vibey.tui.engine.services.interfaces.queue_panel_interface import QueuePanelInterface


class QueuePanel(Static, QueuePanelInterface, metaclass=TuiMeta):
    state: reactive[DashboardState | None] = reactive(None)

    def watch_state(self, state: DashboardState | None) -> None:
        if state is None:
            self.update("[bold]Queue[/bold]\n  Loading...")
            return
        text = Dashboard.format_queue_summary(state.queue_depth)
        self.update(f"[bold underline]QUEUE DEPTH[/bold underline]\n{text}")
