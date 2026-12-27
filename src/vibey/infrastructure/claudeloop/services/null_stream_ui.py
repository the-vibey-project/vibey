# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Any

from vibey.infrastructure.claudeloop.services.interfaces.null_stream_ui_interface import (
    NullStreamUiInterface,
)


class NullStreamUi(NullStreamUiInterface):
    def on_delta(self, text: str, *, turn_id: str, seq: int) -> None:
        del text, turn_id, seq

    def on_turn_boundary(self, *, turn_id: str, attempt: int) -> None:
        del turn_id, attempt

    def on_prompt(self, text: str) -> None:
        del text

    def on_assistant(self, text: str) -> None:
        del text

    def on_tool(self, name: str, summary: str) -> None:
        del name, summary

    def on_status(self, state: dict[str, Any]) -> None:
        del state

    def close(self) -> None:
        return None
