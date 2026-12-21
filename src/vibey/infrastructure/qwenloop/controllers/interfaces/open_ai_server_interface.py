# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `OpenAIServer` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.qwenloop.contracts.chat_message import ChatMessage
    from vibey.domain.qwenloop.models.chat_chunk import ChatChunk
    from vibey.domain.qwenloop.models.model_profile import ModelProfile
    from vibey.domain.qwenloop.models.server_info import ServerInfo


@runtime_checkable
class OpenAiServerInterface(Protocol):
    def inspect(self, profile: ModelProfile) -> ServerInfo | None: ...

    async def install(self, profile: ModelProfile) -> Path: ...

    async def start(self, profile: ModelProfile) -> ServerInfo: ...

    async def health(self, info: ServerInfo) -> bool: ...

    async def chat_stream(
        self, info: ServerInfo, messages: Sequence[ChatMessage]
    ) -> AsyncIterator[ChatChunk]: ...

    async def stop(self, info: ServerInfo) -> None: ...
