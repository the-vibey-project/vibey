# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Where the broker is and how to talk to it."""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlsplit, urlunsplit


@dataclass(frozen=True)
class AmqpSettings:
    """Connection settings for an AMQP 0-9-1 broker."""

    url: str
    connection_name: str = "vibey"
    heartbeat_seconds: int = 60
    publish_timeout_seconds: float = 10.0

    def __post_init__(self) -> None:
        if not self.url.startswith(("amqp://", "amqps://")):
            # The URL can carry a password, so it is never repeated.
            raise ValueError("AmqpSettings.url must start with amqp:// or amqps://")

    def to_redacted_url(self) -> str:
        """The URL with its password replaced by ``***``, safe to log."""
        parts = urlsplit(self.url)
        userinfo, at, host = parts.netloc.rpartition("@")
        user, colon, _ = userinfo.partition(":")
        if not colon:
            return self.url
        return urlunsplit(parts._replace(netloc=f"{user}:***{at}{host}"))
