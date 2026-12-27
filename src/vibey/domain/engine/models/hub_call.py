# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Literal


@dataclass(frozen=True, slots=True)
class HubCall:
    tool: str
    method: Literal["GET", "POST"]
    route: str
    query: tuple[tuple[str, str], ...] = ()
    body: Mapping[str, Any] | None = None
    open_world: bool = False
    """The call reaches the open web through the hub: it may take as long as the hub's web
    deadline, and must never be sent twice."""
