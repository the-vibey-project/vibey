# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import ipaddress
import socket
from collections.abc import Callable, Iterable
from typing import Any
from urllib.parse import urlparse

from vibey.infrastructure.bootstrap.controllers.interfaces.common_interface import CommonInterface
from vibey.infrastructure.bootstrap.services.correlation_filter import CorrelationFilter


class Common(CommonInterface):
    """Shared HTTP helpers for sync and async clients."""

    DEFAULT_TIMEOUT = 30.0

    _BLOCKED_HOSTS = frozenset({"169.254.169.254", "metadata.google.internal"})

    @staticmethod
    def inject_traceparent(headers: dict[str, str] | None) -> dict[str, str]:
        out = dict(headers or {})
        cid = CorrelationFilter.get_correlation_id()
        if cid and "traceparent" not in out:
            out["traceparent"] = f"00-{cid.replace('-', '')[:32]}-{'0' * 16}-01"
        return out

    @staticmethod
    def check_ssrf(
        url: str,
        *,
        allow_private: bool = False,
        resolver: Callable[[str, None], Iterable[Any]] | None = None,
    ) -> None:
        parsed = urlparse(url)
        host = parsed.hostname or ""
        if host in Common._BLOCKED_HOSTS:
            raise ValueError(f"SSRF blocked: {host}")
        if allow_private:
            return
        try:
            for info in (resolver or socket.getaddrinfo)(host, None):
                addr = info[4][0]
                ip = ipaddress.ip_address(addr)
                if ip.is_private or ip.is_loopback or ip.is_link_local:
                    raise ValueError(f"SSRF blocked private address: {addr}")
        except socket.gaierror:
            pass
