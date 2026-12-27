# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ClaudeloopApp` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.claudeloop.models.chat_update import ChatUpdate


@runtime_checkable
class ClaudeloopAppInterface(Protocol):
    @staticmethod
    def chat_update_for_record(
        record: dict[str, Any], *, saw_delta: bool = ..., clear_on_prompt: bool = ...
    ) -> ChatUpdate:
        """Map an events.jsonl record to chat-pane updates."""
        ...
