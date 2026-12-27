# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any
from uuid import UUID


@dataclass(frozen=True, slots=True)
class HubTurn:
    """One chat turn the hub ran (`POST /api/v1/chat/messages`)."""

    reply: str
    tool_calls: tuple[Mapping[str, Any], ...]
    gates: tuple[Mapping[str, Any], ...]
    project_id: UUID | None
