# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class WebhookPosterInterface(Protocol):
    """Delivers one JSON payload to a webhook, and never raises."""

    def post(self, url: str, payload: Mapping[str, Any]) -> tuple[bool, str]:
        """Whether the webhook accepted it, and a detail that never contains `url`."""
        ...
