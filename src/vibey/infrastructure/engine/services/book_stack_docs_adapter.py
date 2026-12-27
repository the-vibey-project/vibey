# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""BookStack Docs adapter implementing the Documentation port (ADR-0042).

Self-hosted BookStack over its token-authenticated JSON API; stdlib urllib only.
"""

from __future__ import annotations

import asyncio
import json
import urllib.error
import urllib.request

from vibey.application.engine.services.interfaces.docs_port_interface import DocsPortInterface
from vibey.domain.engine.services.config import Config
from vibey.infrastructure.engine.services.interfaces.book_stack_docs_adapter_interface import (
    BookStackDocsAdapterInterface,
)
from vibey.infrastructure.engine.services.interfaces.url_opener_interface import (
    UrlOpenerInterface,
)


class BookStackDocsAdapter(BookStackDocsAdapterInterface, DocsPortInterface):
    def __init__(
        self,
        *,
        url: str,
        token_id: str,
        token_secret: str,
        book_id: int = 1,
        opener: UrlOpenerInterface = urllib.request.urlopen,
        timeout: float = Config.DEFAULT_SURFACE_ADAPTER_TIMEOUT_SECONDS,
    ) -> None:
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        self._url = url.rstrip("/")
        self._token_id = token_id
        self._token_secret = token_secret
        self._book_id = book_id
        self._opener = opener
        self._timeout = timeout

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Token {self._token_id}:{self._token_secret}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    async def create_page(
        self, title: str, content: str, *, idempotency_key: str | None = None
    ) -> str:
        # The key is not sent: BookStack's page API has no idempotency field.
        return await asyncio.to_thread(self._create_sync, title, content)

    def _create_sync(self, title: str, content: str) -> str:
        # BookStack's page API names the fields `name` and `html`/`markdown`
        # (verified against the API docs): `title`/`content` would 422.
        payload = json.dumps({"book_id": self._book_id, "name": title, "html": content}).encode(
            "utf-8"
        )
        req = urllib.request.Request(  # nosec B310 - https-only endpoints are config
            f"{self._url}/api/pages", data=payload, headers=self._headers(), method="POST"
        )
        try:
            with self._opener(req, timeout=self._timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise RuntimeError(f"BookStack API error {exc.code}: {exc.reason}") from exc
        return str(data["id"])

    async def update_page(self, page_id: str, content: str) -> None:
        await asyncio.to_thread(self._update_sync, page_id, content)

    def _update_sync(self, page_id: str, content: str) -> None:
        # Update takes the same field names; `html` alone is a valid partial
        # update, and this seam never invents a title it was not given.
        payload = json.dumps({"html": content}).encode("utf-8")
        req = urllib.request.Request(  # nosec B310 - https-only endpoints are config
            f"{self._url}/api/pages/{page_id}",
            data=payload,
            headers=self._headers(),
            method="PUT",
        )
        try:
            with self._opener(req, timeout=self._timeout) as resp:
                resp.read()
        except urllib.error.HTTPError as exc:
            raise RuntimeError(f"BookStack API error {exc.code}: {exc.reason}") from exc
