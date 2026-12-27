# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Matrix `/sync` behind the inbound messaging port (#1513, ADR-0042).

Self-hosted Matrix over stdlib urllib; it asks once and does not long-poll.
"""

from __future__ import annotations

import asyncio
import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from vibey.domain.engine.services.config import Config
from vibey.infrastructure.engine.models.inbound_batch import InboundBatch
from vibey.infrastructure.engine.models.inbound_message import InboundMessage
from vibey.infrastructure.engine.services.interfaces.matrix_messaging_inbound_adapter_interface import (
    MatrixMessagingInboundAdapterInterface,
)
from vibey.infrastructure.engine.services.interfaces.url_opener_interface import (
    UrlOpenerInterface,
)


class MatrixMessagingInboundAdapter(MatrixMessagingInboundAdapterInterface):
    # Asked for per room, so that a busy room is less often cut short.
    TIMELINE_LIMIT = 100

    def __init__(
        self,
        *,
        url: str,
        token: str,
        opener: UrlOpenerInterface = urllib.request.urlopen,
        timeout: float = Config.DEFAULT_SURFACE_ADAPTER_TIMEOUT_SECONDS,
    ) -> None:
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        self._url = url.rstrip("/")
        self._token = token
        self._opener = opener
        self._timeout = timeout

    async def receive(self, since: str | None) -> InboundBatch:
        return await asyncio.to_thread(self._receive_sync, since)

    def _receive_sync(self, since: str | None) -> InboundBatch:
        limit = json.dumps({"room": {"timeline": {"limit": self.TIMELINE_LIMIT}}})
        query = {"timeout": "0", "filter": limit}
        if since is not None:
            query["since"] = since
        req = urllib.request.Request(  # nosec B310 - https-only endpoints are config
            f"{self._url}/_matrix/client/v3/sync?{urllib.parse.urlencode(query)}",
            headers={"Authorization": f"Bearer {self._token}"},
            method="GET",
        )
        try:
            with self._opener(req, timeout=self._timeout) as resp:
                data = json.loads(resp.read())
        except urllib.error.HTTPError as exc:
            raise RuntimeError(f"Matrix API error {exc.code}: {exc.reason}") from exc
        watermark = str(data["next_batch"])
        if since is None:
            return InboundBatch((), watermark)
        messages: list[InboundMessage] = []
        truncated: list[str] = []
        for room, joined in data.get("rooms", {}).get("join", {}).items():
            timeline = joined.get("timeline", {})
            if timeline.get("limited") is True:
                truncated.append(room)
            for event in timeline.get("events", []):
                message = self._message(room, event)
                if message is not None:
                    messages.append(message)
        return InboundBatch(tuple(messages), watermark, tuple(truncated))

    @staticmethod
    def _message(room: str, event: dict[str, Any]) -> InboundMessage | None:
        """A text message, or None: notices are other automations' and are never answered."""
        content = event.get("content", {})
        if event.get("type") != "m.room.message" or content.get("msgtype") != "m.text":
            return None
        return InboundMessage(
            channel_id=room,
            author=str(event.get("sender", "")),
            body=str(content.get("body", "")),
            message_id=str(event.get("event_id", "")),
        )
