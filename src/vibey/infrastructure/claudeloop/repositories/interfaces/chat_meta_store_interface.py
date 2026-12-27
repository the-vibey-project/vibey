# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ChatMetaStore` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.claudeloop.models.chat_meta import ChatMeta


@runtime_checkable
class ChatMetaStoreInterface(Protocol):
    def get(self, session_id: str) -> ChatMeta: ...

    def save(self, meta: ChatMeta) -> None: ...

    def list_all(self) -> list[ChatMeta]: ...

    def delete(self, session_id: str) -> bool: ...

    def rename(self, session_id: str, alias: str) -> ChatMeta: ...

    def set_pinned(self, session_id: str, pinned: bool) -> ChatMeta: ...

    def set_unread(self, session_id: str, unread: bool) -> ChatMeta: ...

    def set_project(self, session_id: str, project: str) -> ChatMeta: ...

    def share(self, session_id: str, *, bundle_dir: Path) -> dict[str, str]: ...
