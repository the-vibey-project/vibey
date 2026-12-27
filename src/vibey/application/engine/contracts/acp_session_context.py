# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from vibey.domain.engine.services.interfaces.acp_session_state_interface import (
    AcpSessionStateInterface,
)


@dataclass(slots=True)
class AcpSessionContext:
    """One ACP session as the agent holds it. Mutable: the agent owns it and a turn updates it."""

    session_id: str
    state: AcpSessionStateInterface
    mode_id: str
    project_id: UUID | None = None
    offered_gates: set[str] = field(default_factory=set)
    """Gates already put to the client in this session (asked, or refused with a reason), so
    none is asked twice."""
    cwd: str = ""
    open_gates: tuple[Mapping[str, Any], ...] = ()
    """The open gates the hub listed with its last turn, oldest first. The local parse reads
    them, as the hub's does, so `/answer 1` and a bare number mean here what they mean there."""
    title: str | None = None
    """The session's title, from its first message; None before one."""
