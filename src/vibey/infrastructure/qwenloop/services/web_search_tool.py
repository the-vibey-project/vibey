# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path

from vibey.capabilities.runners.models.web_grant_names import WebGrantNames
from vibey.domain.qwenloop.models.tool_limits import ToolLimits
from vibey.infrastructure.qwenloop.services.interfaces.shell_environment_interface import (
    ShellEnvironmentInterface,
)
from vibey.infrastructure.qwenloop.services.interfaces.web_search_tool_interface import (
    WebSearchToolInterface,
)
from vibey.infrastructure.qwenloop.services.web_search import WebSearch
from vibey.infrastructure.runners.services.vibey_command import VibeyCommand


class WebSearchTool(WebSearchToolInterface):
    """Tool dispatcher for web search and fetch calls."""

    def __init__(
        self,
        worktree: Path,
        shell_environment: ShellEnvironmentInterface,
        limits: ToolLimits,
        *,
        timeout_seconds: float = WebSearch._WEB_TIMEOUT_SECONDS,
        vibey: str | None = None,
        source: Mapping[str, str] | None = None,
    ) -> None:
        self.worktree = worktree.resolve()
        self._shell_environment = shell_environment
        self.limits = limits
        self.timeout_seconds = timeout_seconds
        self._vibey = vibey
        # This runner's own environment, where the worker marks a session with no web
        # (`VIBEY_WEB_STATE=none`); the mark itself never reaches a model's command.
        self._source = source

    @staticmethod
    def _first(arguments: Mapping[str, object], keys: tuple[str, ...]) -> object:
        for key in keys:
            value = arguments.get(key)
            if value is not None and value != "":
                return value
        return None

    @staticmethod
    def _integer(value: object) -> int | None:
        if value is None:
            return None
        if isinstance(value, int) and not isinstance(value, bool):
            return value
        if isinstance(value, str) and value.strip().lstrip("-").isdigit():
            return int(value.strip())
        raise ValueError(f"expected an integer, got {value!r}")

    async def execute(self, name: str, arguments: Mapping[str, object]) -> dict[str, object]:
        """Dispatch web_search or web_fetch call."""
        environment = self._shell_environment.build()
        source = os.environ if self._source is None else self._source
        searcher = WebSearch(
            self.worktree,
            environment,
            command=self._vibey or VibeyCommand.vibey_command().resolve(),
            state=source.get(WebGrantNames.STATE_NAME, ""),
            timeout_seconds=self.timeout_seconds,
            max_read_chars=self.limits.max_read_chars,
        )
        if not searcher.is_configured:
            return {"error": searcher.unconfigured}

        if name == "web_search":
            query = self._first(arguments, WebSearch._QUERY_KEYS)
            if not isinstance(query, str) or not query.strip():
                return {"error": "web_search needs a query: what to look up"}
            try:
                limit = self._integer(self._first(arguments, WebSearch._LIMIT_KEYS))
            except ValueError as exc:
                return {"error": f"max_results must be an integer: {exc}"}
            return await searcher.search(query, limit=limit or 5)

        url = self._first(arguments, WebSearch._URL_KEYS)
        if not isinstance(url, str) or not url.strip():
            return {"error": "web_fetch needs a url: the page to read"}
        return await searcher.fetch(url)
