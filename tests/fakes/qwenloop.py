# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""In-memory fakes for qwenloop's application ports."""

from collections.abc import AsyncIterator, Sequence
from pathlib import Path

from vibey.domain.qwenloop.contracts.chat_message import ChatMessage
from vibey.domain.qwenloop.models.backend import Backend
from vibey.domain.qwenloop.models.chat_chunk import ChatChunk
from vibey.domain.qwenloop.models.model_profile import ModelProfile
from vibey.domain.qwenloop.models.server_info import ServerInfo


class ScriptedInferenceServer:
    """An inference server held in memory: it answers the turn at each call's index with the
    chunks scripted for it (nothing once the script is exhausted), and records what it was
    asked and every method called."""

    def __init__(
        self,
        turns: Sequence[Sequence[ChatChunk]] = (),
        *,
        info: ServerInfo | None = None,
        healthy: bool = True,
    ) -> None:
        self.turns = [list(turn) for turn in turns]
        self.info = info or ServerInfo(
            Backend.OPENAI_COMPAT, "memory", "http://127.0.0.1:0/v1", False, True
        )
        self.healthy = healthy
        self.calls: list[str] = []
        self.seen: list[list[ChatMessage]] = []

    def inspect(self, profile: ModelProfile) -> ServerInfo | None:
        del profile
        self.calls.append("inspect")
        return self.info

    async def install(self, profile: ModelProfile) -> Path:
        self.calls.append("install")
        return Path("/memory/models") / profile.name

    async def start(self, profile: ModelProfile) -> ServerInfo:
        del profile
        self.calls.append("start")
        return self.info

    async def health(self, info: ServerInfo) -> bool:
        del info
        self.calls.append("health")
        return self.healthy

    async def chat_stream(
        self, info: ServerInfo, messages: Sequence[ChatMessage]
    ) -> AsyncIterator[ChatChunk]:
        del info
        index = len(self.seen)
        self.seen.append(list(messages))
        for chunk in self.turns[index] if index < len(self.turns) else []:
            yield chunk

    async def stop(self, info: ServerInfo) -> None:
        del info
        self.calls.append("stop")
