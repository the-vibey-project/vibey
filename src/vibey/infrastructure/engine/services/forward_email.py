# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools

from vibey.infrastructure.engine.services.interfaces.forward_email_interface import (
    ForwardEmailInterface,
)
from vibey.infrastructure.engine.services.stdlib_smtp_connector import StdlibSmtpConnector


class ForwardEmail(ForwardEmailInterface):
    """Forward Email adapter implementing the Email port (ADR-0042).

    Self-hosted Forward Email (or any SMTP relay) over stdlib smtplib.
    """

    @classmethod
    @functools.cache
    def stdlib_smtp(cls) -> StdlibSmtpConnector:
        return StdlibSmtpConnector()
