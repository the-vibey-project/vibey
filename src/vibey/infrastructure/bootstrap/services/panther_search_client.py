# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import contextlib
import json
from typing import Any

from vibey.infrastructure.bootstrap.repositories.http_session_factory import HttpSessionFactory
from vibey.infrastructure.bootstrap.repositories.interfaces.http_session_factory_interface import (
    HttpSessionFactoryInterface,
)
from vibey.infrastructure.bootstrap.services.interfaces.panther_search_client_interface import (
    PantherSearchClientInterface,
)


class PantherSearchClient(PantherSearchClientInterface):
    """Minimal GraphQL client for reading/searching Panther SIEM events."""

    _SEARCH_QUERY = """
    query SearchEvents($query: String!, $limit: Int) {
      search(query: $query, limit: $limit) {
        events {
          id
          timestamp
          p_event_time
          p_correlation_id
          raw
        }
      }
    }
    """

    def __init__(
        self,
        *,
        api_host: str,
        api_key: str,
        timeout: float = 10.0,
        session_factory: HttpSessionFactoryInterface | None = None,
    ) -> None:
        self._graphql_url = f"{api_host.rstrip('/')}/graphql/v1"
        self._api_key = api_key
        self._timeout = timeout
        self._session: Any = (session_factory or HttpSessionFactory()).create()

    def search(self, query: str, *, limit: int = 100) -> list[dict[str, Any]]:
        payload = json.dumps(
            {"query": self._SEARCH_QUERY, "variables": {"query": query, "limit": limit}}
        ).encode("utf-8")
        headers = {
            "X-API-Key": self._api_key,
            "Content-Type": "application/json",
        }
        try:
            resp = self._session.post(
                self._graphql_url, data=payload, headers=headers, timeout=self._timeout
            )
            status = getattr(resp, "status_code", 0)
            if status != 200:
                return []
            data = resp.json()
            events = data.get("data", {}).get("search", {}).get("events", [])
            return events if isinstance(events, list) else []
        except Exception:
            return []

    def close(self) -> None:
        with contextlib.suppress(Exception):
            self._session.close()
