# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The seam between a run and the model turn scheduler."""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from vibey.domain.qwenloop.contracts.chat_message import ChatMessage
    from vibey.domain.qwenloop.models.chat_chunk import ChatChunk
    from vibey.domain.qwenloop.models.server_info import ServerInfo


class TurnDispatcherInterface(Protocol):
    """Dispatch one complete model request while preserving chunk order."""

    def dispatch(
        self, server: object, info: ServerInfo, messages: Sequence[ChatMessage]
    ) -> AsyncIterator[ChatChunk]: ...
