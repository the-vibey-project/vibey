# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import base64
import http.client
import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from vibey.domain.engine.services.config import Config
from vibey.infrastructure.engine.models.rabbit_mq_api_error import RabbitMqApiError
from vibey.infrastructure.engine.models.rabbit_mq_unreachable import RabbitMqUnreachable
from vibey.infrastructure.engine.services.interfaces.rabbit_mq_management_api_interface import (
    RabbitMqManagementApiInterface,
)
from vibey.infrastructure.engine.services.interfaces.url_opener_interface import (
    UrlOpenerInterface,
)


class RabbitMqManagementApi(RabbitMqManagementApiInterface):
    """Authenticated requests to one broker's management API, scoped to one vhost."""

    def __init__(
        self,
        *,
        url: str,
        username: str,
        password: str,
        vhost: str = "/",
        opener: UrlOpenerInterface = urllib.request.urlopen,
        timeout: float = Config.DEFAULT_SURFACE_ADAPTER_TIMEOUT_SECONDS,
    ) -> None:
        # The bus adapter builds this class, so the guard here covers both.
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        parsed = urllib.parse.urlsplit(url.strip())
        if parsed.username is not None or parsed.password is not None or "@" in parsed.netloc:
            # A credential in the URL is logged with every error the URL appears in, and
            # urllib reads `user:pw@host` with no port as a host whose port is `pw@host`.
            # The credentials have their own keys, sent as a header, never as text.
            raise ValueError(
                "the RabbitMQ management URL must not carry credentials; set [bus] "
                "username and password (VIBEY_BUS_USERNAME, VIBEY_BUS_PASSWORD) instead"
            )
        self._url = url.strip().rstrip("/")
        self._password = password
        credentials = base64.b64encode(f"{username}:{password}".encode()).decode()
        self._auth = {"Authorization": f"Basic {credentials}"}
        self.vhost = urllib.parse.quote(vhost, safe="")
        """The vhost, percent-encoded for a path segment."""
        self._opener = opener
        self._timeout = timeout

    def name(self, value: str) -> str:
        """A queue, exchange or policy name, percent-encoded for a path segment."""
        return urllib.parse.quote(value, safe="")

    def request(self, method: str, path: str, payload: dict[str, object] | None = None) -> Any:
        """One call; the decoded JSON, or None for an empty body. An HTTP error is a
        `RabbitMqApiError` naming the status, never a silent None."""
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        headers = dict(self._auth)
        if body is not None:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(  # nosec B310 - https-only endpoints are config
            f"{self._url}/api/{path}", data=body, headers=headers, method=method
        )
        try:
            with self._opener(req, timeout=self._timeout) as resp:
                raw = resp.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            raise RabbitMqApiError(exc.code, self._scrubbed(str(exc.reason))) from None
        except (OSError, ValueError, http.client.HTTPException) as exc:
            # `from None`: the original exception's text can quote the URL.
            raise RabbitMqUnreachable(
                f"cannot reach the RabbitMQ management API: {type(exc).__name__}: "
                f"{self._scrubbed(str(exc))}"
            ) from None
        return json.loads(raw) if raw.strip() else None

    def _scrubbed(self, text: str) -> str:
        """`text` with the password replaced, whatever quoted it. The username is not a
        secret, and replacing it would mangle every host named after it."""
        return text.replace(self._password, "***") if self._password else text
