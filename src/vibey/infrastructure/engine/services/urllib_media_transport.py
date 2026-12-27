# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import asyncio
import urllib.error
import urllib.request
from collections.abc import Mapping
from typing import Any

from vibey.infrastructure.engine.contracts.transport_response import TransportResponse
from vibey.infrastructure.engine.models.media_transport_error import MediaTransportError
from vibey.infrastructure.engine.services._no_redirect import _NoRedirect
from vibey.infrastructure.engine.services.interfaces.urllib_media_transport_interface import (
    UrllibMediaTransportInterface,
)


class UrllibMediaTransport(UrllibMediaTransportInterface):
    """Declared by ``MediaTransportInterface`` above. Blocking urllib on a worker thread, so the
    event loop (and the worker's heartbeat) never waits on a provider."""

    def __init__(self) -> None:
        self._opener = urllib.request.build_opener(_NoRedirect)

    async def request(
        self,
        method: str,
        url: str,
        *,
        headers: Mapping[str, str],
        body: bytes | None,
        timeout: float,
        max_bytes: int,
    ) -> TransportResponse:
        return await asyncio.to_thread(self._send, method, url, headers, body, timeout, max_bytes)

    def _send(
        self,
        method: str,
        url: str,
        headers: Mapping[str, str],
        body: bytes | None,
        timeout: float,
        max_bytes: int,
    ) -> TransportResponse:
        request = urllib.request.Request(url, data=body, method=method, headers=dict(headers))  # noqa: S310 - scheme is validated by MediaConfig
        try:
            with self._opener.open(request, timeout=timeout) as response:  # noqa: S310
                return TransportResponse(response.status, self._read(response, max_bytes))
        except urllib.error.HTTPError as error:
            with error:
                return TransportResponse(error.code, self._read(error, 4096))
        except MediaTransportError:
            raise
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            raise MediaTransportError(type(error).__name__) from None

    @staticmethod
    def _read(stream: Any, limit: int) -> bytes:
        data: bytes = stream.read(limit + 1)
        if len(data) > limit:
            raise MediaTransportError("response over the size limit")
        return data
