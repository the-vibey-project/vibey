# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `StdlibSmtpConnector` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.services.interfaces.smtp_session_interface import (
        SmtpSessionInterface,
    )


@runtime_checkable
class StdlibSmtpConnectorInterface(Protocol):
    def plain(self, host: str, port: int, *, timeout: float) -> SmtpSessionInterface: ...

    def implicit_tls(self, host: str, port: int, *, timeout: float) -> SmtpSessionInterface: ...
