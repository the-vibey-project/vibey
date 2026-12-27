# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Plane adapter implementing the Tracker port (ADR-0042).

Self-hosted Plane (sovereign ticketing default) over stdlib urllib.
"""

from __future__ import annotations

import asyncio
import json
import urllib.error
import urllib.request

from vibey.application.engine.services.interfaces.issue_tracker_port_interface import (
    IssueTrackerPortInterface,
)
from vibey.domain.engine.services.config import Config
from vibey.infrastructure.engine.services.interfaces.plane_tracker_adapter_interface import (
    PlaneTrackerAdapterInterface,
)
from vibey.infrastructure.engine.services.interfaces.url_opener_interface import (
    UrlOpenerInterface,
)


class PlaneTrackerAdapter(PlaneTrackerAdapterInterface, IssueTrackerPortInterface):
    def __init__(
        self,
        *,
        url: str,
        token: str,
        workspace_slug: str,
        project_id: str,
        opener: UrlOpenerInterface = urllib.request.urlopen,
        timeout: float = Config.DEFAULT_SURFACE_ADAPTER_TIMEOUT_SECONDS,
    ) -> None:
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        self._url = url.rstrip("/")
        self._token = token
        self._workspace_slug = workspace_slug
        self._project_id = project_id
        self._opener = opener
        self._timeout = timeout

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def _work_items_url(self) -> str:
        # Plane's work-item routes are workspace-scoped (verified against the
        # API reference): /api/v1/workspaces/{workspace_slug}/projects/
        # {project_id}/work-items/. The field is `name`, per the same docs.
        return (
            f"{self._url}/api/v1/workspaces/{self._workspace_slug}"
            f"/projects/{self._project_id}/work-items/"
        )

    async def create_ticket(
        self, title: str, description: str, *, idempotency_key: str | None = None
    ) -> str:
        return await asyncio.to_thread(self._create_sync, title, description, idempotency_key)

    def _create_sync(self, title: str, description: str, idempotency_key: str | None) -> str:
        body = {"name": title, "description": description}
        if idempotency_key is not None:
            body |= {"external_source": "vibey", "external_id": idempotency_key}
        payload = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(  # nosec B310 - https-only endpoints are config
            self._work_items_url(),
            data=payload,
            headers=self._headers(),
            method="POST",
        )
        try:
            with self._opener(req, timeout=self._timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            # Plane answers a duplicate external_source + external_id with 409 and the
            # existing work item's id.
            if exc.code == 409 and idempotency_key is not None:
                existing = self._existing_id(exc)
                if existing is not None:
                    return existing
            raise RuntimeError(f"Plane API error {exc.code}: {exc.reason}") from exc
        return str(data["id"])

    def _existing_id(self, conflict: urllib.error.HTTPError) -> str | None:
        try:
            body = json.loads(conflict.read().decode("utf-8"))
        except ValueError:
            return None
        if isinstance(body, dict) and "id" in body:
            return str(body["id"])
        return None

    async def get_ticket_status(self, ticket_id: str) -> str:
        return await asyncio.to_thread(self._status_sync, ticket_id)

    def _status_sync(self, ticket_id: str) -> str:
        req = urllib.request.Request(  # nosec B310 - https-only endpoints are config
            f"{self._work_items_url()}{ticket_id}/",
            headers=self._headers(),
            method="GET",
        )
        try:
            with self._opener(req, timeout=self._timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                raise KeyError(f"ticket {ticket_id!r} not found") from exc
            raise RuntimeError(f"Plane API error {exc.code}: {exc.reason}") from exc
        state = data.get("state") or data.get("name") or "unknown"
        if isinstance(state, dict):
            state = state.get("name") or "unknown"
        return str(state)
