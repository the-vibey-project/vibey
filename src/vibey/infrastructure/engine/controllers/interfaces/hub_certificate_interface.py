# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `HubCertificate` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

import datetime as _dt
import ssl
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.hub_tls import HubTls


@runtime_checkable
class HubCertificateInterface(Protocol):
    def ensure(self, names: frozenset[str], now: _dt.datetime) -> HubTls:
        """The certificate, made on first call for `names`; later calls read the one made."""
        ...

    def client_context(self) -> ssl.SSLContext:
        """A client TLS context that trusts this hub's certificate and nothing else: no system store, no other authority, the hostname checked. The file is read without following a link and refused unless it is this account's alone; a missing or unreadable one raises `OSError` (`ssl.SSLError` is one), a file that is not text `ValueError`."""
        ...

    @staticmethod
    def fingerprint(pem: bytes) -> str:
        """The SHA-256 of the certificate's DER encoding, as lower-case hex."""
        ...
