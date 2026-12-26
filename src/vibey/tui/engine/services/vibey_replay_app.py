# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Sequence
from contextlib import suppress
from pathlib import Path
from typing import ClassVar
from uuid import uuid4

from textual.app import App, ComposeResult
from textual.binding import BindingType
from textual.containers import Horizontal, Vertical
from textual.reactive import reactive
from textual.widgets import Footer, Header

from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.phase import Phase
from vibey.infrastructure.runners.models.tui_meta import TuiMeta
from vibey.tui.engine.models.dashboard_state import DashboardState
from vibey.tui.engine.services.circuits_panel import CircuitsPanel
from vibey.tui.engine.services.interfaces.vibey_replay_app_interface import VibeyReplayAppInterface
from vibey.tui.engine.services.ledger_panel import LedgerPanel
from vibey.tui.engine.services.queue_panel import QueuePanel
from vibey.tui.engine.services.status_panel import StatusPanel
from vibey.tui.engine.services.vibey_dashboard_app import VibeyDashboardApp
from vibey.tui.engine.services.worktrees_panel import WorktreesPanel


class VibeyReplayApp(App[None], VibeyReplayAppInterface, metaclass=TuiMeta):
    CSS = VibeyDashboardApp.CSS

    BINDINGS: ClassVar[list[BindingType]] = [
        ("q", "quit", "Quit"),
        ("space", "toggle_play", "Play/Pause"),
        ("right", "next_step", "Next Step"),
        ("n", "next_step", "Next Step"),
        ("left", "prev_step", "Prev Step"),
        ("p", "prev_step", "Prev Step"),
    ]

    current_step: reactive[int] = reactive(0)
    is_playing: reactive[bool] = reactive(False)

    def __init__(
        self,
        *,
        states: Sequence[DashboardState],
        playback_speed_hz: float = 1.0,
    ) -> None:
        super().__init__()
        self._states = list(states) or [
            DashboardState(
                project_id=uuid4(),
                project_name="unknown",
                repo_path=Path("."),
                phase=Phase.INTAKE,
                cycle=1,
                max_cycles=1,
                visual_decision=None,
                deployment_decision=None,
                queue_depth=dict.fromkeys(JobState, 0),
                circuits=(),
                active_worktrees=(),
                ledger_tail=(),
            )
        ]
        self._playback_speed = playback_speed_hz

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Horizontal():
            with Vertical(id="left-pane"):
                yield StatusPanel(id="status-panel")
                yield QueuePanel(id="queue-panel")
                yield CircuitsPanel(id="circuits-panel")
                yield WorktreesPanel(id="worktrees-panel")
            yield LedgerPanel(id="ledger-panel")
        yield Footer()

    def on_mount(self) -> None:
        self._update_ui()
        if self._playback_speed > 0:
            interval = 1.0 / self._playback_speed
            self.set_interval(interval, self._tick)

    def _tick(self) -> None:
        if self.is_playing and self.current_step < len(self._states) - 1:
            self.current_step += 1

    def watch_current_step(self, new_val: int) -> None:
        self._update_ui()

    def _update_ui(self) -> None:
        if not self._states:
            return
        state = self._states[self.current_step]
        max_step = len(self._states) - 1
        with suppress(Exception):
            status_panel = self.query_one("#status-panel", StatusPanel)
            status_panel.state = state
            vis = f" | Visual: {state.visual_decision}" if state.visual_decision else ""
            dep = f" | Deploy: {state.deployment_decision}" if state.deployment_decision else ""
            status_panel.update(
                f"[bold cyan]vibey (REPLAY)[/bold cyan]  Step {self.current_step}/{max_step}\n"
                f"Project: {state.project_name}  ({state.project_id})\n"
                f"Phase:   [bold green]{state.phase_label}[/bold green]  | "
                f"Cycle: {state.cycle}/{state.max_cycles}{vis}{dep}\n"
                f"Repo:    {state.repo_path}\n"
                f"Status:  {state.status_line}"
            )

            self.query_one("#queue-panel", QueuePanel).state = state
            self.query_one("#circuits-panel", CircuitsPanel).state = state
            self.query_one("#worktrees-panel", WorktreesPanel).state = state
            self.query_one("#ledger-panel", LedgerPanel).state = state

    def action_next_step(self) -> None:
        if self.current_step < len(self._states) - 1:
            self.current_step += 1

    def action_prev_step(self) -> None:
        if self.current_step > 0:
            self.current_step -= 1

    def action_toggle_play(self) -> None:
        self.is_playing = not self.is_playing
