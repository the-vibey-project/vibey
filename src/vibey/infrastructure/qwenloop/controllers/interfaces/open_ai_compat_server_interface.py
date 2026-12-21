# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `OpenAICompatServer` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.qwenloop.models.model_profile import ModelProfile
    from vibey.domain.qwenloop.models.server_info import ServerInfo


@runtime_checkable
class OpenAiCompatServerInterface(Protocol):
    @property
    def profile(self) -> ModelProfile:
        """What a run records about the model: the endpoint serves it, so it pins nothing."""
        ...

    def inspect(self, profile: ModelProfile) -> ServerInfo: ...

    async def install(self, profile: ModelProfile) -> Path: ...

    async def start(self, profile: ModelProfile) -> ServerInfo: ...

    async def health(self, info: ServerInfo) -> bool: ...

    async def stop(self, info: ServerInfo) -> None:
        """Never stops a server qwenloop did not start."""
        ...

    async def check(self) -> str:
        """The served model id matching `model`, or RuntimeError saying what is wrong."""
        ...
