# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from typing import Any

from vibey.domain.codexloop.models.rate_limit_window import RateLimitWindow
from vibey.infrastructure.codexloop.contracts.error_payload import ErrorPayload
from vibey.infrastructure.codexloop.models.error_event import ErrorEvent
from vibey.infrastructure.codexloop.models.item_completed import ItemCompleted
from vibey.infrastructure.codexloop.models.item_started import ItemStarted
from vibey.infrastructure.codexloop.models.rate_limits_updated import RateLimitsUpdated
from vibey.infrastructure.codexloop.models.thread_started import ThreadStarted
from vibey.infrastructure.codexloop.models.turn_completed import TurnCompleted
from vibey.infrastructure.codexloop.models.turn_failed import TurnFailed
from vibey.infrastructure.codexloop.models.turn_started import TurnStarted
from vibey.infrastructure.codexloop.models.unknown_event import UnknownEvent
from vibey.infrastructure.codexloop.models.usage import Usage
from vibey.infrastructure.codexloop.services.interfaces.events_interface import EventsInterface


class Events(EventsInterface):
    """Forgiving parser for ``codex exec --json`` JSONL events (R3, R4)."""

    _ERROR_PATHS: tuple[tuple[str, ...], ...] = (
        ("error",),
        ("payload", "error"),
        ("item", "error"),
        ("turn", "error"),
    )

    CodexEvent = (
        ThreadStarted
        | TurnStarted
        | TurnCompleted
        | TurnFailed
        | ItemStarted
        | ItemCompleted
        | RateLimitsUpdated
        | ErrorEvent
        | UnknownEvent
    )

    @staticmethod
    def _rate_limits_blob(obj: Mapping[str, Any]) -> object:
        if "rate_limits" in obj:
            return obj["rate_limits"]
        payload = obj.get("payload")
        if isinstance(payload, Mapping) and "rate_limits" in payload:
            return payload["rate_limits"]
        return None

    @staticmethod
    def _window(value: object, *, now: datetime) -> RateLimitWindow | None:
        if not isinstance(value, Mapping):
            return None
        try:
            minutes = Events._opt_int(value.get("window_minutes"))
            if minutes is None:
                return None
            return RateLimitWindow(
                used_percent=Events._opt_float(value.get("used_percent")),
                window_minutes=minutes,
                resets_at=Events._resets_at(value, now=now),
            )
        except (TypeError, ValueError, OverflowError, OSError):
            return None

    @staticmethod
    def _resets_at(window: Mapping[str, Any], *, now: datetime) -> datetime | None:
        raw_at = window.get("resets_at")
        if isinstance(raw_at, bool):
            raw_at = None
        if isinstance(raw_at, int | float):
            try:
                return datetime.fromtimestamp(float(raw_at), tz=UTC)
            except (OSError, OverflowError, ValueError):
                return None
        raw_in = window.get("resets_in_seconds")
        if isinstance(raw_in, bool):
            raw_in = None
        if isinstance(raw_in, int | float):
            try:
                return now + timedelta(seconds=float(raw_in))
            except (OverflowError, ValueError):
                return None
        return None

    @staticmethod
    def _usage(value: object) -> Usage | None:
        if not isinstance(value, Mapping):
            return None
        return Usage(
            input_tokens=Events._opt_int(value.get("input_tokens")),
            cached_input_tokens=Events._opt_int(value.get("cached_input_tokens")),
            output_tokens=Events._opt_int(value.get("output_tokens")),
            reasoning_output_tokens=Events._opt_int(value.get("reasoning_output_tokens")),
        )

    @staticmethod
    def _item(value: object) -> dict[str, object] | None:
        if not isinstance(value, Mapping):
            return None
        return dict(value)

    @staticmethod
    def _extract_error(obj: Mapping[str, Any]) -> ErrorPayload | None:
        for path in Events._ERROR_PATHS:
            found = Events._dig(obj, path)
            if found is None:
                continue
            payload = Events._error_payload(found)
            if payload is not None:
                return payload
        return None

    @staticmethod
    def _dig(obj: Mapping[str, Any], path: tuple[str, ...]) -> object | None:
        current: object = obj
        for key in path:
            if not isinstance(current, Mapping) or key not in current:
                return None
            current = current[key]
        return current

    @staticmethod
    def _error_payload(value: object) -> ErrorPayload | None:
        if isinstance(value, str):
            return ErrorPayload(code=None, type=None, message=value, status=None)
        if not isinstance(value, Mapping):
            return None
        return ErrorPayload(
            code=Events._opt_str(value.get("code")),
            type=Events._opt_str(value.get("type")),
            message=Events._opt_str(value.get("message")),
            status=Events._opt_int(value.get("status")),
        )

    @staticmethod
    def _opt_str(value: object) -> str | None:
        if isinstance(value, str):
            return value
        return None

    @staticmethod
    def _opt_int(value: object) -> int | None:
        if isinstance(value, bool):
            return None
        if isinstance(value, int):
            return value
        if isinstance(value, float) and value.is_integer():
            return int(value)
        return None

    @staticmethod
    def _opt_float(value: object) -> float | None:
        if isinstance(value, bool) or not isinstance(value, int | float):
            return None
        return float(value)
