# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Any

from vibey.infrastructure.claudeloop.models.stream_ui_state import StreamUiState
from vibey.infrastructure.claudeloop.services.interfaces.buffering_stream_ui_interface import (
    BufferingStreamUiInterface,
)


class BufferingStreamUi(BufferingStreamUiInterface):
    """In-process stream sink used when Textual is not yet running / for tests."""

    def __init__(self) -> None:
        self.state = StreamUiState()
        self.deltas: list[tuple[str, str, int]] = []
        self.prompts: list[str] = []
        self.assistants: list[str] = []
        self.closed = False
        self._saw_delta_this_turn = False

    def on_delta(self, text: str, *, turn_id: str, seq: int) -> None:
        self.deltas.append((text, turn_id, seq))
        self.state.assistant += text
        self._saw_delta_this_turn = True

    def on_turn_boundary(self, *, turn_id: str, attempt: int) -> None:
        del turn_id
        self.state.attempt = attempt
        self._saw_delta_this_turn = False

    def on_prompt(self, text: str) -> None:
        self.prompts.append(text)
        self._saw_delta_this_turn = False

    def on_assistant(self, text: str) -> None:
        # When tokens already streamed this turn, skip duplicating the final blob.
        if self._saw_delta_this_turn:
            return
        if text:
            self.assistants.append(text)
            self.state.assistant += text

    def on_tool(self, name: str, summary: str) -> None:
        self.state.tools.append(f"{name}: {summary}")
        self.state.tools = self.state.tools[-50:]

    def on_status(self, state: dict[str, Any]) -> None:
        if "model" in state:
            self.state.model = str(state["model"])
        if "effort" in state:
            self.state.effort = str(state["effort"])
        if "phase" in state:
            self.state.phase = str(state["phase"])
        if "dollars_spent" in state:
            self.state.spend = float(state["dollars_spent"])
        if "run_id" in state:
            self.state.run_id = str(state["run_id"])
        if "trace_id" in state:
            self.state.trace_id = str(state["trace_id"])

    def close(self) -> None:
        self.closed = True
