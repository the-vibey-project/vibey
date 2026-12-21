# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import MutableMapping
from typing import Any

from vibey.infrastructure.codexloop.services.redact_support import RedactSupport


class RedactionProcessor:
    """structlog processor that recursively redacts secrets in the event dict."""

    def __call__(
        self,
        _logger: object,
        _method_name: str,
        event_dict: MutableMapping[str, Any],
    ) -> MutableMapping[str, Any]:
        redacted = RedactSupport.redact(dict(event_dict))
        if not isinstance(redacted, dict):
            return event_dict
        return redacted
