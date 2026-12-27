# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Wazuh SIEM adapter implementing the SIEM port (ADR-0042).

Self-hosted Wazuh over its indexer's document API with stdlib urllib only.
Audit events land directly in the named index, where the manager's rules and
the dashboard can correlate them; no agent install, no syslog surgery. The
indexer auto-creates an index on first write.
"""

from __future__ import annotations

import asyncio
import base64
import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, datetime

from vibey.application.engine.services.interfaces.siem_port_interface import SiemPortInterface
from vibey.domain.engine.services.config import Config
from vibey.infrastructure.engine.services.interfaces.url_opener_interface import (
    UrlOpenerInterface,
)
from vibey.infrastructure.engine.services.interfaces.wazuh_siem_adapter_interface import (
    WazuhSiemAdapterInterface,
)


class WazuhSiemAdapter(WazuhSiemAdapterInterface, SiemPortInterface):
    def __init__(
        self,
        *,
        url: str,
        username: str | None = None,
        password: str | None = None,
        opener: UrlOpenerInterface = urllib.request.urlopen,
        timeout: float = Config.DEFAULT_SURFACE_ADAPTER_TIMEOUT_SECONDS,
    ) -> None:
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        self._url = url.strip().rstrip("/")
        self._auth: dict[str, str] = {}
        if username is not None and password is not None:
            credentials = base64.b64encode(f"{username}:{password}".encode()).decode()
            self._auth = {"Authorization": f"Basic {credentials}"}
        self._opener = opener
        self._timeout = timeout

    async def send_event(
        self, index: str, event: dict[str, object], *, idempotency_key: str | None = None
    ) -> None:
        await asyncio.to_thread(self._send_sync, index, event, idempotency_key)

    def _send_sync(self, index: str, event: dict[str, object], idempotency_key: str | None) -> None:
        document = {"timestamp": datetime.now(UTC).isoformat(), **event}
        url, method = f"{self._url}/{index}/_doc", "POST"
        if idempotency_key is not None:
            # The indexer's document API: PUT _doc/<id> creates that document or overwrites it.
            url, method = f"{url}/{urllib.parse.quote(idempotency_key, safe='')}", "PUT"
        req = urllib.request.Request(  # nosec B310 - https-only endpoints are config
            url,
            data=json.dumps(document).encode("utf-8"),
            headers={**self._auth, "Content-Type": "application/json"},
            method=method,
        )
        try:
            with self._opener(req, timeout=self._timeout) as resp:
                resp.read()
        except urllib.error.HTTPError as exc:
            raise RuntimeError(f"SIEM index failed: HTTP {exc.code}") from exc
