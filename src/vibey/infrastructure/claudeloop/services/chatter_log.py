# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
from typing import Any

from vibey.domain.claudeloop.services.truncated_text import TruncatedText
from vibey.infrastructure.claudeloop.services.interfaces.chatter_log_interface import (
    ChatterLogInterface,
)


class ChatterLog(ChatterLogInterface):
    """Helpers for emitting chatter.* events at the configured verbosity."""

    @staticmethod
    def chatter_payload(
        text: str,
        *,
        mode: str,
        extra: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        """Build a chatter payload for the given mode, or None when off."""
        return TruncatedText.chatter_event_payload(text, mode=mode, extra=extra)

    @staticmethod
    def summarize_tool(name: str, raw: object, *, mode: str) -> dict[str, Any] | None:
        if mode == "off":
            return None
        try:
            rendered = raw if isinstance(raw, str) else json.dumps(raw, default=str)
        except TypeError:
            rendered = repr(raw)
        return ChatterLog.chatter_payload(rendered, mode=mode, extra={"name": name})
