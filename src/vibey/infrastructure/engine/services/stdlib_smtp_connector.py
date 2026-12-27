# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import smtplib

from vibey.infrastructure.engine.services.interfaces.smtp_session_interface import (
    SmtpSessionInterface,
)
from vibey.infrastructure.engine.services.interfaces.stdlib_smtp_connector_interface import (
    StdlibSmtpConnectorInterface,
)


class StdlibSmtpConnector(StdlibSmtpConnectorInterface):
    """Opens real connections with `smtplib`, each bounded by the timeout it is given."""

    def plain(self, host: str, port: int, *, timeout: float) -> SmtpSessionInterface:
        return smtplib.SMTP(host, port, timeout=timeout)

    def implicit_tls(self, host: str, port: int, *, timeout: float) -> SmtpSessionInterface:
        return smtplib.SMTP_SSL(host, port, timeout=timeout)
