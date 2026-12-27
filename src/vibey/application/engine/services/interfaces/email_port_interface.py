# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The Email port seam (ADR-0042)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class EmailPortInterface(Protocol):
    """Common protocol for sovereign and paid email relays."""

    async def send_email(
        self, to_addr: str, subject: str, body: str, *, idempotency_key: str | None = ...
    ) -> None:
        """Send a transactional email message.

        The key names one logical message and fixes its Message-ID; SMTP cannot deduplicate,
        so the surface lane guards it (ADR-0047 §8).
        """
        ...
