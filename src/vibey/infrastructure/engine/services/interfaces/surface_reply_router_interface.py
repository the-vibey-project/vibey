# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One reply queue for a process, and the calls waiting on it."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.surface_reply import SurfaceReply


@runtime_checkable
class SurfaceReplyRouterInterface(Protocol):
    async def reply_to(self) -> str:
        """The queue replies are to be sent to, declared and consumed on first use."""
        ...

    def expect(self, request_id: str) -> asyncio.Future[SurfaceReply]:
        """A future for the reply to ``request_id``; asking twice is a caller's bug."""
        ...

    def forget(self, request_id: str) -> None:
        """Stop waiting for ``request_id``, as after a timeout."""
        ...

    async def close(self) -> None:
        """Stop consuming and cancel every waiting future; a second call does nothing."""
        ...
