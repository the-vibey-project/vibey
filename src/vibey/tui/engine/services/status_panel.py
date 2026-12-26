# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from textual.reactive import reactive
from textual.widgets import Static

from vibey.infrastructure.runners.models.tui_meta import TuiMeta
from vibey.tui.engine.models.dashboard_state import DashboardState
from vibey.tui.engine.services.interfaces.status_panel_interface import StatusPanelInterface


class StatusPanel(Static, StatusPanelInterface, metaclass=TuiMeta):
    state: reactive[DashboardState | None] = reactive(None)

    def watch_state(self, state: DashboardState | None) -> None:
        if state is None:
            self.update("[bold]Status[/bold]\n  Loading...")
            return
        vis = f" | Visual: {state.visual_decision}" if state.visual_decision else ""
        dep = f" | Deploy: {state.deployment_decision}" if state.deployment_decision else ""
        text = (
            f"[bold cyan]Project:[/] {state.project_name} ({state.project_id})\n"
            f"[bold cyan]Phase:[/] [green]{state.phase_label}[/] | "
            f"[bold cyan]Cycle:[/] {state.cycle}/{state.max_cycles}{vis}{dep}\n"
            f"[bold cyan]Repo:[/] {state.repo_path}\n"
            f"[bold cyan]Status:[/] {state.status_line}"
        )

        self.update(f"[bold underline]PROJECT STATUS[/bold underline]\n{text}")
