# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

from vibey.infrastructure.gh.services.interfaces.review_transport_interface import (
    ReviewTransportInterface,
)

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.interfaces.sized_chat_interface import SizedChatInterface


@runtime_checkable
class OllamaReviewTransportInterface(ReviewTransportInterface, Protocol):
    """The direct route: one `/api/chat` request through `SizedChat`."""

    def chat(self) -> SizedChatInterface: ...
