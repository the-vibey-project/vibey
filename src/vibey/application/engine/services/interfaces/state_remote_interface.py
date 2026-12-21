# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.remote_head import RemoteHead


@runtime_checkable
class StateRemoteInterface(Protocol):
    """The branch the sealed snapshot lives on."""

    @property
    def name(self) -> str:
        """Which repository and branch, as the watermark records it."""
        ...

    async def head(self) -> RemoteHead | None:
        """The branch's head and what it holds, or None when there is no branch yet."""
        ...

    async def at(self, commit: str) -> bytes | None:
        """What the branch held at `commit`, or None when the commit cannot be reached."""
        ...

    async def push(self, data: bytes, parent: str | None) -> str:
        """Commit `data` on top of `parent` (None: start the branch) and move the branch to
        it only if the branch is still at `parent`; raises `RemoteMoved` when it is not."""
        ...
