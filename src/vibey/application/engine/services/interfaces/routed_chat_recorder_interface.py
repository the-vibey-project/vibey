# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.pinned_chat_request import PinnedChatRequest
    from vibey.application.engine.contracts.routed_chat_answer import RoutedChatAnswer


@runtime_checkable
class RoutedChatRecorderInterface(Protocol):
    """Records every routed answer (sub-doctrine 7.c)."""

    async def record(self, request: PinnedChatRequest, answer: RoutedChatAnswer) -> None:
        """An implementation that cannot record says so, and never drops the record
        silently."""
        ...
