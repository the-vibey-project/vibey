# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from typing import Any

from vibey.infrastructure.engine.models.search_hit import SearchHit
from vibey.infrastructure.engine.services.guarded_opener import GuardedOpener
from vibey.infrastructure.engine.services.interfaces.brave_backend_interface import (
    BraveBackendInterface,
)
from vibey.infrastructure.engine.services.search import Search


class BraveBackend(BraveBackendInterface):
    """The Brave Search API: the backup. It needs a key, and the query goes to Brave."""

    name = "brave"

    def __init__(
        self,
        api_key: str,
        *,
        timeout_seconds: float = Search.DEFAULT_TIMEOUT_SECONDS,
        opener: Callable[..., Any] | None = None,
    ) -> None:
        self._key = api_key
        self._timeout = timeout_seconds
        self._opener = opener if opener is not None else GuardedOpener(Search._BRAVE_ENDPOINT)

    def __repr__(self) -> str:
        return "BraveBackend(api_key=<hidden>)"

    def search(self, query: str, limit: int) -> list[SearchHit]:
        url = Search._BRAVE_ENDPOINT + "?" + urllib.parse.urlencode({"q": query, "count": limit})
        request = urllib.request.Request(  # nosec B310 - a fixed https endpoint
            url, headers={"Accept": "application/json", "X-Subscription-Token": self._key}
        )
        body = Search._get_json(self._opener, request, self._timeout, self.name)
        web = body.get("web")
        results = web.get("results") if isinstance(web, dict) else None
        hits = [
            hit
            for item in (results if isinstance(results, list) else [])
            if isinstance(item, dict)
            and (hit := Search._hit(item.get("title"), item.get("url"), item.get("description")))
        ]
        return hits[:limit]
