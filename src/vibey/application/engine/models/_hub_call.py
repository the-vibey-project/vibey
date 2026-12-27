# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from uuid import UUID

from vibey.application.engine.contracts.hub_turn import HubTurn
from vibey.domain.engine.services.host_tool import HostTool


@dataclass(slots=True)
class _HubCall:
    """How far one turn's hub call got, so a cancel reports it once and truthfully."""

    call_id: str
    request_id: str
    tool: HostTool
    """The tool the call was announced as."""
    project_id: UUID | None
    """The project the command was parsed with, which the hub is asked with: a folder lookup
    that moves the session's project while the call is announced never changes what this turn
    runs (SP-ACP Task 11b-ii, Task 5 review N9)."""
    announcing: asyncio.Task[None]
    """The `pending` frame's write. Once started it runs to the end even if the turn is
    cancelled, so a frame that reached the client is always closed by the settle."""
    task: asyncio.Task[HubTurn] | None = None
    closing: asyncio.Task[None] | None = None
    """The closing frame's write (`completed` or `failed`). Like the `pending` frame it runs to
    the end even if the turn is cancelled, so the close the client was promised is sent once."""
