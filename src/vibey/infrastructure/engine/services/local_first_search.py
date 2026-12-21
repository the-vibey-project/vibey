# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Local-first search: the rule every search vibey controls follows (operator ruling 2026-11-21).

Per query, with no state carried between queries but the once-per-process notice:

1. The local SearXNG is asked. Its answer is the answer, **including an empty one**: a healthy
   SearXNG that found nothing has not failed, and Brave is not asked.
2. Only when SearXNG failed (refused, timed out, any HTTP error, not JSON, no results list, or
   every engine it asked failed) **and** a Brave key is configured does the query go to Brave.
   Before it is sent, the first such query in the process is said on standard error
   (`BackupNotice`); every Brave answer says `backend: brave` and why.
3. With no key, the failure is raised: what was tried, where, and how to fix it.

The key is only ever in this process. An engine session never runs this rule at all: its
`vibey search` asks the hub, which runs it in its own process (`hub_search.py`), or has no search
(SP-LOOPS Phase 6, `session.py`).

Declared by `interfaces/local_first_search_interface.py` (ADR-0016).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from vibey.infrastructure.engine.models.search_answer import SearchAnswer
from vibey.infrastructure.engine.models.web_search_error import WebSearchError
from vibey.infrastructure.engine.models.web_search_settings import WebSearchSettings
from vibey.infrastructure.engine.services.backup_notice import BackupNotice
from vibey.infrastructure.engine.services.brave_backend import BraveBackend
from vibey.infrastructure.engine.services.interfaces.backup_notice_interface import (
    BackupNoticeInterface,
)
from vibey.infrastructure.engine.services.interfaces.local_first_search_interface import (
    LocalFirstSearchInterface,
)
from vibey.infrastructure.engine.services.interfaces.search_backend_interface import (
    SearchBackendInterface,
)
from vibey.infrastructure.engine.services.search import Search
from vibey.infrastructure.engine.services.searxng_backend import SearxngBackend


class LocalFirstSearch(LocalFirstSearchInterface):
    """Declared by `interfaces/local_first_search_interface.py::LocalFirstSearchInterface`."""

    def __init__(
        self,
        primary: SearchBackendInterface,
        backup: SearchBackendInterface | None,
        *,
        searxng_url: str,
        notice: BackupNoticeInterface = BackupNotice.process_backup_notice(),
    ) -> None:
        self._primary = primary
        self._backup = backup
        self._searxng_url = searxng_url
        self._notice = notice

    def __repr__(self) -> str:
        backup = "brave" if self._backup is not None else "none"
        return f"LocalFirstSearch(searxng={Search.display_url(self._searxng_url)!r}, backup={backup!r})"

    @classmethod
    def from_settings(
        cls,
        settings: WebSearchSettings,
        *,
        opener: Callable[..., Any] | None = None,
        notice: BackupNoticeInterface = BackupNotice.process_backup_notice(),
    ) -> LocalFirstSearch:
        """The local SearXNG the settings name, with Brave behind it when they hold a key."""
        primary = SearxngBackend(
            settings.searxng_url,
            timeout_seconds=settings.timeout_seconds,
            opener=opener,
            instance=settings.searxng_instance,
            identity_ttl_seconds=settings.identity_ttl_seconds,
        )
        backup = (
            BraveBackend(
                settings.brave_key, timeout_seconds=settings.timeout_seconds, opener=opener
            )
            if settings.brave_key is not None
            else None
        )
        return cls(
            primary,
            backup,
            searxng_url=settings.searxng_url,
            notice=notice,
        )

    def answer(self, query: str, limit: int) -> SearchAnswer:
        try:
            hits = self._primary.search(query, limit)
        except WebSearchError as failure:
            return self._fall_back(query, limit, failure.reason)
        return SearchAnswer(hits=tuple(hits), backend="searxng")

    def _fall_back(self, query: str, limit: int, reason: str) -> SearchAnswer:
        where = Search.display_url(self._searxng_url)
        if self._backup is None:
            raise WebSearchError(
                f"the local SearXNG at {where} did not answer ({reason})"
                " and no Brave backup is configured: start SearXNG there (`vibey doctor` says"
                f" whether it answers) or point {Search.SEARXNG_URL_ENV} at yours; a Brave key"
                f" ({Search.BRAVE_KEY_ENV} or {Search.BRAVE_KEY_ALIAS_ENV}) is used only as a backup",
                reason=reason,
            )
        # Said before the query is sent: from here on it has left the machine.
        notice = self._notice.announce(reason)
        try:
            hits = self._backup.search(query, limit)
        except WebSearchError as second:
            raise WebSearchError(
                f"local SearXNG unavailable ({reason}); the Brave backup failed too ({second})",
                reason=reason,
            ) from None
        return SearchAnswer(
            hits=tuple(hits), backend="brave", notice=notice, fallback_reason=reason
        )
