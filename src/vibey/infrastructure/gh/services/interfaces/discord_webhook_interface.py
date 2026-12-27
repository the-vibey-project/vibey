# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DiscordWebhook` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class DiscordWebhookInterface(Protocol):
    @staticmethod
    def redact(text: str, url: str) -> str:
        """`text` with the webhook, and any other URL, removed: the URL IS the credential."""
        ...

    def post(self, url: str, payload: Mapping[str, Any]) -> tuple[bool, str]: ...
