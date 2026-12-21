# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True, eq=False)
class _Pending:
    """One write waiting for the hub: a session's create (`seq` 0), or one of its events."""

    session_id: str
    seq: int
    kind: str = ""
    payload: Mapping[str, Any] = field(default_factory=dict)
    cwd: str = ""
