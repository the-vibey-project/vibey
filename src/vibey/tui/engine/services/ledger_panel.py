# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from textual.reactive import reactive
from textual.widgets import Static

from vibey.infrastructure.runners.models.tui_meta import TuiMeta
from vibey.tui.engine.controllers.dashboard import Dashboard
from vibey.tui.engine.models.dashboard_state import DashboardState
from vibey.tui.engine.services.interfaces.ledger_panel_interface import LedgerPanelInterface


class LedgerPanel(Static, LedgerPanelInterface, metaclass=TuiMeta):
    state: reactive[DashboardState | None] = reactive(None)

    def watch_state(self, state: DashboardState | None) -> None:
        if state is None:
            self.update("[bold]Ledger Tail[/bold]\n  Loading...")
            return
        if not state.ledger_tail:
            text = "  (no ledger events yet)"
        else:
            text = "\n".join(Dashboard.format_event_row(ev) for ev in reversed(state.ledger_tail))
        self.update(f"[bold underline]LEDGER TAIL (Recent Events)[/bold underline]\n{text}")
