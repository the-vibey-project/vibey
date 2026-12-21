# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Web` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.web_search_settings import WebSearchSettings
    from vibey.infrastructure.engine.services.interfaces.backup_notice_interface import (
        BackupNoticeInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.page_fetcher_interface import (
        PageFetcherInterface,
    )


@runtime_checkable
class WebInterface(Protocol):
    @staticmethod
    def vibey_command(argv0: str, which: Callable[[str], str | None] = ...) -> str:
        """The `vibey` that is running now, as an absolute path a session can execute."""
        ...

    @staticmethod
    def web_search_line(settings: WebSearchSettings) -> str:
        """The worker's one-line statement of where web search reaches."""
        ...

    @staticmethod
    def run_search(
        query: str,
        limit: int | None,
        as_json: bool,
        *,
        environ: Mapping[str, str],
        opener: Callable[..., Any] | None = ...,
        notice: BackupNoticeInterface = ...,
        hub: Any | None = ...,
    ) -> int:
        """Search, print, and return the exit code. A person: the local SearXNG, or the Brave backup when it failed and a key is set (said once on standard error). A session: the hub, with its own token, or no search at all and why (exit 78)."""
        ...

    @staticmethod
    def run_fetch(
        url: str,
        max_chars: int | None,
        as_json: bool,
        *,
        fetcher: PageFetcherInterface | None = ...,
        environ: Mapping[str, str] | None = ...,
        hub: Any | None = ...,
    ) -> int:
        """Fetch one page as text, print, and return the exit code. A person: through the guarded fetch the hub serves agents (SP-ACP Task 11a), in this process (`fetcher`). A session: the hub, with its own token, or no fetch at all and why (exit 78)."""
        ...

    @staticmethod
    def search_command(query: str, limit: int | None = ..., as_json: bool = ...) -> None:
        """Search the web through vibey's local SearXNG (Brave only as a backup), for any loop."""
        ...

    @staticmethod
    def fetch_command(url: str, max_chars: int | None = ..., as_json: bool = ...) -> None:
        """Read one public web page as plain text, guarded as the hub's own fetch is ([web])."""
        ...
