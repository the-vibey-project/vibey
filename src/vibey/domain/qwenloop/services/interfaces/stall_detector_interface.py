# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `StallDetector` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.qwenloop.contracts.chat_message import ChatMessage


@runtime_checkable
class StallDetectorInterface(Protocol):
    @staticmethod
    def estimate_tokens(text: str) -> int: ...

    @staticmethod
    def call_signature(name: str, arguments: object) -> str:
        """One tool call as a comparable string: the tool and exactly what it was given."""
        ...

    @staticmethod
    def work_summary(dropped: Sequence[ChatMessage]) -> str:
        """What the dropped messages did, read off their tool calls: files written, edited and read, and the last shell commands with how each ended."""
        ...

    @staticmethod
    def renew_transcript(
        transcript: list[ChatMessage], threshold_tokens: int
    ) -> tuple[list[ChatMessage], int]:
        """The transcript, with everything but its head and newest messages replaced by a summary once it passes `threshold_tokens`; and how many messages that replaced (0 when it did not)."""
        ...

    def observe(self, signatures: Sequence[str]) -> bool: ...
