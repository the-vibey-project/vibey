# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import asyncio
from dataclasses import dataclass

from vibey.application.engine.contracts.hub_tool_result import HubToolResult


@dataclass(slots=True)
class _GateCall:
    """How far asking one gate got, so a cancel closes it once and truthfully."""

    call_id: str
    request_id: str
    announcing: asyncio.Task[None]
    """The `pending` frame's write; it runs to the end even if the turn is cancelled."""
    answering: asyncio.Task[HubToolResult] | None = None
    closing: asyncio.Task[None] | None = None
    """The closing frame's write; like the `pending` frame it runs to the end under a cancel,
    so the close is sent once and never dropped."""
