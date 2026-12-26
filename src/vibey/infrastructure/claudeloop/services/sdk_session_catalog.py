# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""SessionCatalog over claude_agent_sdk.list_sessions() / get_session_info().

Never parses ~/.claude/projects/*.jsonl directly — that format is explicitly
documented as changing between Claude Code releases. This is the supported
replacement for find_most_recent_session() in the legacy script."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime

from claude_agent_sdk import SDKSessionInfo, list_sessions

from vibey.domain.claudeloop.models.session_ref import SessionRef
from vibey.infrastructure.claudeloop.services.interfaces.sdk_session_catalog_interface import (
    SdkSessionCatalogInterface,
)


class SdkSessionCatalog(SdkSessionCatalogInterface):
    _UNKNOWN_CWD = "(unknown)"

    def __init__(
        self, *, list_sessions: Callable[..., list[SDKSessionInfo]] = list_sessions
    ) -> None:
        self._list_sessions = list_sessions

    def most_recent(self, cwd: str) -> SessionRef | None:
        sessions = self._list_sessions(directory=cwd, limit=1)
        if not sessions:
            return None
        return SdkSessionCatalog._to_session_ref(sessions[0], cwd)

    def list_all(self, cwd: str | None = None) -> list[SessionRef]:
        sessions = self._list_sessions(directory=cwd)
        return [
            SdkSessionCatalog._to_session_ref(s, cwd or s.cwd or SdkSessionCatalog._UNKNOWN_CWD)
            for s in sessions
        ]

    @staticmethod
    def _to_session_ref(info: SDKSessionInfo, cwd: str) -> SessionRef:
        resolved_cwd = info.cwd or cwd or SdkSessionCatalog._UNKNOWN_CWD
        # SDKSessionInfo.last_modified is milliseconds since the epoch (confirmed
        # against a live claude_agent_sdk.list_sessions() call — a 13-digit int,
        # not the 10-digit seconds form; datetime.fromtimestamp() on the raw
        # value raises ValueError('year 58576 is out of range') otherwise).
        last_modified: datetime | None = None
        if isinstance(info.last_modified, int | float):
            last_modified = datetime.fromtimestamp(info.last_modified / 1000, tz=UTC)
        preview = (info.first_prompt or "")[:200] or None
        return SessionRef(
            session_id=info.session_id,
            cwd=resolved_cwd,
            last_modified=last_modified,
            git_branch=info.git_branch,
            first_prompt_preview=preview,
        )
