# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One page as plain text, for a model that named the URL, through the hub's guarded fetch.

`vibey fetch` run by a person and the DESIGN stage's web research read a page here (SP-ACP Task
11a, P-9b-2). An engine session never does: its `vibey fetch` (and so the local runners'
`web_fetch` tool, which runs it) asks the hub with the session's own token, and the hub reads the
page through `GuardedPageFetch` and charges the session's `[web]` budget (SP-LOOPS Phase 6,
`session_hub_client.py`). A URL a model chose is attacker-influenced, so this is never weaker than what the hub serves an agent (`GuardedPageFetch`, read
with the same policy, `domain/web_tools.py`):

- the URL must be a public http(s) target, every spelling of an address read the way the hub
  reads it (no decimal, octal or hex IPv4, no local, internal or metadata name, IPv4-mapped and
  NAT64 addresses judged by the address inside them);
- every address a name resolves to must be public, and the one checked is the one connected to;
- every redirect is a new target, checked again, never from https down to http;
- fixed headers, nothing compressed, only the person's content types, bounded in bytes,
  characters, hops and one deadline in all.

The bounds and host lists are `[web]` from the person's own `vibey.toml`, narrowed by the one in
the folder this runs in (`WEB_SETTINGS.load_trusted`): a project's folder may only tighten
them. `max_chars` a caller asks for may lower `[web] max_chars`, never raise it.

Unlike the hub's fetch it spends no budget and writes no ledger record: it runs in a person's
own terminal or in the worker, where the act is theirs. Declared by
`interfaces/page_fetcher_interface.py` (ADR-0016).
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from vibey.application.engine.services.interfaces.web_fetch_port_interface import (
    WebFetchPortInterface,
)
from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.web_tool_failed import WebToolFailed
from vibey.domain.engine.models.web_tool_refused import WebToolRefused
from vibey.domain.engine.models.web_tool_settings import WebToolSettings
from vibey.domain.engine.services.interfaces.web_tool_policy_interface import WebToolPolicyInterface
from vibey.domain.engine.services.web_tools import WebTools
from vibey.infrastructure.engine.models.fetched_page import FetchedPage
from vibey.infrastructure.engine.models.web_fetch_error import WebFetchError
from vibey.infrastructure.engine.services.guarded_page_fetch import GuardedPageFetch
from vibey.infrastructure.engine.services.interfaces.page_fetcher_interface import (
    PageFetcherInterface,
)
from vibey.infrastructure.engine.services.user_config_folder import UserConfigFolder
from vibey.infrastructure.engine.services.web_tool_settings_loader import WebToolSettingsLoader


class PageFetcher(PageFetcherInterface):
    """Declared by `interfaces/page_fetcher_interface.py::PageFetcherInterface`."""

    @staticmethod
    def own_web_settings() -> WebToolSettings:
        """`[web]` from the person's own `vibey.toml`, narrowed by the current folder's.

        Module-level by design: the default of `PageFetcher`'s `settings` seam, kept here so the test
        suite can stand another in for the developer's own file."""
        return WebToolSettingsLoader.web_settings().load_trusted(
            UserConfigFolder().vibey_toml(), Path.cwd() / "vibey.toml"
        )

    def __init__(
        self,
        *,
        settings: Callable[[], WebToolSettings] = lambda: PageFetcher.own_web_settings(),
        fetch: WebFetchPortInterface | None = None,
        policy: WebToolPolicyInterface = WebTools.web_tool_policy(),
    ) -> None:
        self._settings = settings
        self._fetch = fetch if fetch is not None else GuardedPageFetch(policy=policy)
        self._policy = policy

    def fetch(self, url: str, *, max_chars: int | None = None) -> FetchedPage:
        """The page at `url` as text. Raises `WebFetchError`, naming the cause and never the
        URL, when it is refused or cannot be read. Never call it from inside a running event
        loop: it runs the guarded fetch's own."""
        try:
            settings = self._settings()
        except ConfigError as exc:
            raise WebFetchError(f"[web] cannot be read: {exc}") from None
        if max_chars is not None and max_chars < settings.max_chars:
            try:
                settings = replace(settings, max_chars=max_chars)
            except ValueError as exc:  # below what `[web] max_chars` allows (review 1 N-3)
                raise WebFetchError(str(exc)) from None
        try:
            target = self._policy.target(url, settings)
            page = asyncio.run(self._fetch.fetch(target, settings))
        except (WebToolRefused, WebToolFailed) as exc:
            raise WebFetchError(str(exc)) from None
        return FetchedPage(url=page.url, title=page.title, text=page.text, truncated=page.truncated)
