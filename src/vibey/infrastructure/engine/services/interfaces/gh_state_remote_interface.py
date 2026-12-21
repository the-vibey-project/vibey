# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `GhStateRemote` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.remote_head import RemoteHead
    from vibey.infrastructure.engine.models.state_sync_settings import StateSyncSettings
    from vibey.infrastructure.engine.services.interfaces.command_executor_interface import (
        CommandExecutorInterface,
    )


@runtime_checkable
class GhStateRemoteInterface(Protocol):
    @classmethod
    async def resolve(
        cls,
        settings: StateSyncSettings,
        *,
        executor: CommandExecutorInterface | None = ...,
        gh: str = ...,
    ) -> GhStateRemoteInterface:
        """The remote for the declared repository, or for the working directory's."""
        ...

    @property
    def name(self) -> str: ...

    async def head(self) -> RemoteHead | None: ...

    async def at(self, commit: str) -> bytes | None: ...

    async def push(self, data: bytes, parent: str | None) -> str: ...
