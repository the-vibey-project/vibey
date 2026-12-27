# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import asyncio
import hashlib
from email.message import EmailMessage

from vibey.application.engine.services.interfaces.email_port_interface import EmailPortInterface
from vibey.domain.engine.services.config import Config
from vibey.infrastructure.engine.services.forward_email import ForwardEmail
from vibey.infrastructure.engine.services.interfaces.forward_email_adapter_interface import (
    ForwardEmailAdapterInterface,
)
from vibey.infrastructure.engine.services.interfaces.smtp_connector_interface import (
    SmtpConnectorInterface,
)


class ForwardEmailAdapter(ForwardEmailAdapterInterface, EmailPortInterface):
    def __init__(
        self,
        *,
        smtp_host: str,
        smtp_port: int,
        username: str | None = None,
        password: str | None = None,
        from_email: str | None = None,
        timeout: float = Config.DEFAULT_SURFACE_ADAPTER_TIMEOUT_SECONDS,
        connector: SmtpConnectorInterface | None = None,
    ) -> None:
        if connector is None:
            connector = ForwardEmail.stdlib_smtp()
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        self._connector = connector
        self._smtp_host = smtp_host
        self._smtp_port = smtp_port
        self._username = username
        self._password = password
        self._from_email = from_email or username or "vibey@localhost"
        self._timeout = timeout

    async def send_email(
        self, to_addr: str, subject: str, body: str, *, idempotency_key: str | None = None
    ) -> None:
        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = self._from_email
        message["To"] = to_addr
        if idempotency_key is not None:
            # A courtesy to receivers, not a guarantee: SMTP cannot deduplicate, the guard does.
            digest = hashlib.sha256(idempotency_key.encode("utf-8")).hexdigest()[:32]
            domain = self._from_email.rpartition("@")[2] if "@" in self._from_email else ""
            message["Message-ID"] = f"<vibey.{digest}@{domain or 'localhost'}>"
        message.set_content(body)
        await asyncio.to_thread(self._send_sync, message)

    def _send_sync(self, message: EmailMessage) -> None:
        # Port 465 is implicit TLS: opening plain SMTP there fails the
        # handshake (or greets in plaintext). STARTTLS is only for submission
        # ports such as 587.
        if self._smtp_port == 465:
            with self._connector.implicit_tls(
                self._smtp_host, self._smtp_port, timeout=self._timeout
            ) as server:
                if self._password:
                    server.login(self._username or "", self._password)
                server.send_message(message)
            return
        with self._connector.plain(
            self._smtp_host, self._smtp_port, timeout=self._timeout
        ) as server:
            server.ehlo()
            if self._password:
                server.starttls()
                server.ehlo()
                server.login(self._username or "", self._password)
            server.send_message(message)
