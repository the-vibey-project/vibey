# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import asyncio
from collections.abc import Mapping
from collections.abc import Set as AbstractSet
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from vibey.domain.engine.services.interfaces.acp_session_state_interface import (
    AcpSessionStateInterface,
)


@dataclass(slots=True)
class _Follow:
    """One session's feed: where it stands in the ledger and what it still holds."""

    session_id: str
    project_id: UUID
    state: AcpSessionStateInterface | None
    """The session's turn state; None follows live whatever `live_between_turns` says."""
    offered_gates: AbstractSet[str]
    """The prompter's record of the gates put to the session: read, never written."""
    watermark: int = 0
    history: list[str] = field(default_factory=list)
    """The phases the project has been in, oldest first, each change once."""
    held: list[tuple[int, Mapping[str, Any]]] = field(default_factory=list)
    """Events read but not yet sent (between turns), by `seq`, oldest first."""
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    failures: int = 0
    """Failed reads in a row; the retry waits longer with each."""
    task: asyncio.Task[None] | None = None
    refused: dict[str, None] = field(default_factory=dict)
    """The gates whose spend refusal this feed said, oldest first (an ordered set), at most
    `pending_events_max`; past that the oldest is forgotten, at worst saying one again."""

    @property
    def cursor(self) -> int:
        """Where the next read starts: after what is held, or after the watermark."""
        return self.held[-1][0] if self.held else self.watermark
