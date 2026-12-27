# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Native chat/session metadata under `.claudeloop/chats/`."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any


@dataclass
class ChatMeta:
    session_id: str
    alias: str | None = None
    pinned: bool = False
    unread: bool = False
    project: str | None = None
    share_token: str | None = None
    updated_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ChatMeta:
        return cls(
            session_id=str(data["session_id"]),
            alias=data.get("alias"),
            pinned=bool(data.get("pinned", False)),
            unread=bool(data.get("unread", False)),
            project=data.get("project"),
            share_token=data.get("share_token"),
            updated_at=str(data.get("updated_at") or datetime.now(UTC).isoformat()),
        )
