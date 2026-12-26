# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.pinned_chat_request import PinnedChatRequest
    from vibey.application.engine.contracts.routed_chat_answer import RoutedChatAnswer


@runtime_checkable
class SovereignChatPortInterface(Protocol):
    """Asks one question of the sovereign loop, which decides the seat that answers."""

    async def ask(self, request: PinnedChatRequest) -> RoutedChatAnswer:
        """The model's JSON object under the request's schema, or ValueError when the
        answer is not an object."""
        ...
