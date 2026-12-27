# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Jira relay adapter for the Tracker port: declared-only, never a default (8.b, #1511).

Jira REST v2 over stdlib urllib. The request and response shapes follow Atlassian's documented
API; no call to a real Jira has verified them.

Jira keeps no idempotency key, so a keyed create is best effort: the key's digest becomes a
label, and an issue already carrying it is returned instead of a second one. Jira indexes new
issues with a delay, so a repeat inside that delay can still create a duplicate.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from vibey.application.engine.services.interfaces.issue_tracker_port_interface import (
    IssueTrackerPortInterface,
)
from vibey.domain.engine.services.config import Config
from vibey.infrastructure.engine.services.interfaces.jira_tracker_adapter_interface import (
    JiraTrackerAdapterInterface,
)
from vibey.infrastructure.engine.services.interfaces.url_opener_interface import (
    UrlOpenerInterface,
)


class JiraTrackerAdapter(JiraTrackerAdapterInterface, IssueTrackerPortInterface):
    def __init__(
        self,
        *,
        base_url: str,
        project_key: str,
        token: str,
        auth_scheme: str,
        username: str | None = None,
        issue_type: str = "Task",
        opener: UrlOpenerInterface = urllib.request.urlopen,
        timeout: float = Config.DEFAULT_SURFACE_ADAPTER_TIMEOUT_SECONDS,
    ) -> None:
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        if auth_scheme == "bearer":
            self._authorization = f"Bearer {token}"
        elif auth_scheme == "basic":
            if not username:
                raise ValueError("basic auth_scheme needs a username")
            encoded = base64.b64encode(f"{username}:{token}".encode()).decode("ascii")
            self._authorization = f"Basic {encoded}"
        else:
            raise ValueError("auth_scheme must be 'basic' or 'bearer'")
        if not base_url.startswith(("https://", "http://")):
            raise ValueError(f"jira base_url must be an http(s) URL: {base_url!r}")
        self._api = f"{base_url.rstrip('/')}/rest/api/2"
        self._project_key = project_key
        self._issue_type = issue_type
        self._opener = opener
        self._timeout = timeout

    async def create_ticket(
        self, title: str, description: str, *, idempotency_key: str | None = None
    ) -> str:
        return await asyncio.to_thread(self._create_sync, title, description, idempotency_key)

    async def get_ticket_status(self, ticket_id: str) -> str:
        return await asyncio.to_thread(self._status_sync, ticket_id)

    def _create_sync(self, title: str, description: str, idempotency_key: str | None) -> str:
        fields: dict[str, Any] = {
            "project": {"key": self._project_key},
            "summary": title,
            "description": description,
            "issuetype": {"name": self._issue_type},
        }
        if idempotency_key is not None:
            label = f"vibey-key-{hashlib.sha256(idempotency_key.encode()).hexdigest()[:32]}"
            existing = self._labelled(label)
            if existing is not None:
                return existing
            fields["labels"] = [label]
        data = self._call(f"{self._api}/issue", "POST", {"fields": fields})
        key = data.get("key")
        if not key:
            raise RuntimeError("Jira created an issue but returned no key")
        return str(key)

    def _labelled(self, label: str) -> str | None:
        query = urllib.parse.urlencode(
            {
                "jql": f'project = "{self._project_key}" AND labels = "{label}"',
                "fields": "key",
                "maxResults": 1,
            }
        )
        issues = self._call(f"{self._api}/search?{query}", "GET")["issues"]
        return str(issues[0]["key"]) if issues else None

    def _status_sync(self, ticket_id: str) -> str:
        url = f"{self._api}/issue/{urllib.parse.quote(ticket_id, safe='')}?fields=status"
        try:
            data = self._call(url, "GET")
        except RuntimeError as exc:
            cause = exc.__cause__
            if isinstance(cause, urllib.error.HTTPError) and cause.code == 404:
                raise KeyError(f"ticket {ticket_id!r} not found") from cause
            raise
        status = (data.get("fields") or {}).get("status") or {}
        return str(status.get("name") or "unknown")

    def _call(self, url: str, method: str, body: dict[str, Any] | None = None) -> Any:
        req = urllib.request.Request(  # nosec B310 - https-only endpoints are config
            url,
            data=None if body is None else json.dumps(body).encode("utf-8"),
            headers={
                "Authorization": self._authorization,
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method=method,
        )
        try:
            with self._opener(req, timeout=self._timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise RuntimeError(f"Jira API error {exc.code}: {exc.reason}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Jira unreachable: {exc.reason}") from exc
