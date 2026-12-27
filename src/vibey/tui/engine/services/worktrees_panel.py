# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from textual.reactive import reactive
from textual.widgets import Static

from vibey.infrastructure.runners.models.tui_meta import TuiMeta
from vibey.tui.engine.models.dashboard_state import DashboardState
from vibey.tui.engine.services.interfaces.worktrees_panel_interface import WorktreesPanelInterface


class WorktreesPanel(Static, WorktreesPanelInterface, metaclass=TuiMeta):
    state: reactive[DashboardState | None] = reactive(None)

    def watch_state(self, state: DashboardState | None) -> None:
        if state is None:
            self.update("[bold]Worktrees[/bold]\n  Loading...")
            return
        if not state.active_worktrees:
            text = "  (none active)"
        else:
            text = "\n".join(f"  • {wt}" for wt in state.active_worktrees)
        self.update(f"[bold underline]ACTIVE WORKTREES[/bold underline]\n{text}")
