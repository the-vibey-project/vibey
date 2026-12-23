# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Where the broker is and how to talk to it."""

from __future__ import annotations

from dataclasses import dataclass, field
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


@dataclass(frozen=True)
class AmqpSettings:
    """Connection settings for an AMQP 0-9-1 broker."""

    url: str = field(repr=False)  # it can carry a password
    connection_name: str = "vibey"
    heartbeat_seconds: int = 60
    publish_timeout_seconds: float = 10.0

    def __post_init__(self) -> None:
        if not self.url.startswith(("amqp://", "amqps://")):
            # The URL can carry a password, so it is never repeated.
            raise ValueError("AmqpSettings.url must start with amqp:// or amqps://")

    def to_connection_url(self, connection_name: str) -> str:
        """The URL to connect with, carrying the heartbeat and ``connection_name``.

        aiormq reads both from the URL query; aio-pika ignores them as keywords when it is
        given a URL string. The result is as secret as ``url``."""
        parts = urlsplit(self.url)
        query = [
            (key, value)
            for key, value in parse_qsl(parts.query, keep_blank_values=True)
            if key not in ("name", "heartbeat")
        ]
        query += [("name", connection_name), ("heartbeat", str(self.heartbeat_seconds))]
        return urlunsplit(parts._replace(query=urlencode(query)))

    def to_redacted_url(self) -> str:
        """The URL with anything secret replaced by ``***``, safe to log.

        A password holding an unencoded ``/``, ``?`` or ``#`` ends the netloc early and leaves
        its ``@`` further along, so such a URL shows only its scheme: what cannot be located
        cannot be masked.
        """
        hidden = f"{self.url.partition('://')[0]}://***"
        try:
            parts = urlsplit(self.url)
        except ValueError:
            return hidden
        if "@" in f"{parts.path}{parts.query}{parts.fragment}":
            return hidden
        userinfo, at, host = parts.netloc.rpartition("@")
        user, colon, _ = userinfo.partition(":")
        netloc = f"{user}:***{at}{host}" if colon and at else parts.netloc
        query = "***" if parts.query else ""
        fragment = "***" if parts.fragment else ""
        return urlunsplit(parts._replace(netloc=netloc, query=query, fragment=fragment))
