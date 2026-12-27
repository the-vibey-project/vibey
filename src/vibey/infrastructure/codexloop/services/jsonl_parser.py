# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

from vibey.domain.codexloop.models.plan_windows import PlanWindows
from vibey.infrastructure.codexloop.models.error_event import ErrorEvent
from vibey.infrastructure.codexloop.models.item_completed import ItemCompleted
from vibey.infrastructure.codexloop.models.item_started import ItemStarted
from vibey.infrastructure.codexloop.models.rate_limits_updated import RateLimitsUpdated
from vibey.infrastructure.codexloop.models.thread_started import ThreadStarted
from vibey.infrastructure.codexloop.models.turn_completed import TurnCompleted
from vibey.infrastructure.codexloop.models.turn_failed import TurnFailed
from vibey.infrastructure.codexloop.models.turn_started import TurnStarted
from vibey.infrastructure.codexloop.models.unknown_event import UnknownEvent
from vibey.infrastructure.codexloop.services.events import Events
from vibey.infrastructure.codexloop.services.interfaces.jsonl_parser_interface import (
    JsonlParserInterface,
)


class JsonlParser(JsonlParserInterface):
    """Parse one JSONL line at a time. Unknown and malformed input never raises."""

    def __init__(self, *, now: datetime | None = None) -> None:
        self._now = now
        self.malformed_count = 0

    def parse_line(self, line: str) -> Events.CodexEvent | None:
        stripped = line.strip()
        if not stripped:
            return None
        try:
            decoded: object = json.loads(stripped)
        except json.JSONDecodeError:
            self.malformed_count += 1
            return None
        if not isinstance(decoded, dict):
            self.malformed_count += 1
            return None
        return self._parse_obj(decoded)

    def _parse_obj(self, obj: dict[str, Any]) -> Events.CodexEvent | None:
        event_type = obj.get("type")
        if not isinstance(event_type, str) or not event_type:
            return None
        match event_type:
            case "thread.started":
                return ThreadStarted(thread_id=Events._opt_str(obj.get("thread_id")))
            case "turn.started":
                return TurnStarted()
            case "turn.completed":
                return TurnCompleted(usage=Events._usage(obj.get("usage")))
            case "turn.failed":
                return TurnFailed(error=Events._extract_error(obj))
            case "item.started":
                return ItemStarted(item=Events._item(obj.get("item")))
            case "item.completed":
                return ItemCompleted(item=Events._item(obj.get("item")))
            case "rate_limits.updated":
                return RateLimitsUpdated(plan_windows=self._plan_windows(obj))
            case "event_msg":
                payload = obj.get("payload")
                if isinstance(payload, Mapping) and payload.get("type") == "token_count":
                    return RateLimitsUpdated(plan_windows=self._plan_windows(obj))
                return UnknownEvent(type=event_type)
            case "error":
                return ErrorEvent(error=Events._extract_error(obj))
            case _:
                return UnknownEvent(type=event_type)

    def _plan_windows(self, obj: Mapping[str, Any]) -> PlanWindows | None:
        blob = Events._rate_limits_blob(obj)
        if blob is None:
            return None
        if not isinstance(blob, Mapping):
            return None
        now = self._now if self._now is not None else datetime.now(UTC)
        return PlanWindows(
            primary=Events._window(blob.get("primary"), now=now),
            secondary=Events._window(blob.get("secondary"), now=now),
            plan_type=Events._opt_str(blob.get("plan_type")),
            limit_reached=Events._opt_str(blob.get("rate_limit_reached_type")),
        )
