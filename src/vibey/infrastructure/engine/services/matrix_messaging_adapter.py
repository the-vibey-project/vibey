# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Matrix/Element adapter implementing the Instant Messenger port (ADR-0042).

Self-hosted Matrix over stdlib urllib; sovereign default for instant messaging.
"""

from __future__ import annotations

import asyncio
import json
import urllib.error
import urllib.parse
import urllib.request
import uuid

from vibey.application.engine.services.interfaces.messaging_port_interface import (
    MessagingPortInterface,
)
from vibey.domain.engine.services.config import Config
from vibey.infrastructure.engine.services.interfaces.matrix_messaging_adapter_interface import (
    MatrixMessagingAdapterInterface,
)
from vibey.infrastructure.engine.services.interfaces.url_opener_interface import (
    UrlOpenerInterface,
)


class MatrixMessagingAdapter(MatrixMessagingAdapterInterface, MessagingPortInterface):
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

    async def send_message(
        self, channel_id: str, message: str, *, idempotency_key: str | None = None
    ) -> None:
        await asyncio.to_thread(self._send_sync, channel_id, message, idempotency_key)

    def _send_sync(self, channel_id: str, message: str, idempotency_key: str | None) -> None:
        payload = json.dumps({"msgtype": "m.text", "body": message}).encode("utf-8")
        # The transaction ID must be unique per send: deriving it from the
        # message text reuses one ID for a repeated message, and Matrix treats
        # the second PUT as the first request's idempotent retry -- the second
        # notification is silently dropped.
        # A caller's key names one logical message, so reusing it is the intended deduplication.
        txn_id = f"vibey-{uuid.uuid4() if idempotency_key is None else idempotency_key}"
        req = urllib.request.Request(  # nosec B310 - https-only endpoints are config
            f"{self._url}/_matrix/client/v3/rooms/{channel_id}/send/m.room.message/"
            f"{urllib.parse.quote(txn_id, safe='')}",
            data=payload,
            headers={
                "Authorization": f"Bearer {self._token}",
                "Content-Type": "application/json",
            },
            method="PUT",
        )
        try:
            with self._opener(req, timeout=self._timeout) as resp:
                resp.read()
        except urllib.error.HTTPError as exc:
            raise RuntimeError(f"Matrix API error {exc.code}: {exc.reason}") from exc
