# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.services.interfaces.smtp_session_interface import (
        SmtpSessionInterface,
    )


@runtime_checkable
class SmtpConnectorInterface(Protocol):
    """Opens SMTP connections. The declared seam a test substitutes for the network.

    Every open is bounded by `timeout` seconds, which is required, so no connection can be made
    without a bound (gap K3).
    """

    def plain(self, host: str, port: int, *, timeout: float) -> SmtpSessionInterface:
        """A plain SMTP connection, upgraded with STARTTLS by the caller on submission ports."""
        ...

    def implicit_tls(self, host: str, port: int, *, timeout: float) -> SmtpSessionInterface:
        """A connection that is TLS from the first byte (port 465)."""
        ...
