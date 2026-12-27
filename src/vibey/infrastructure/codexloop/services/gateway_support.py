# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path

from vibey.application.codexloop.contracts.token_usage import TokenUsage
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
from vibey.infrastructure.codexloop.services.events import Events
from vibey.infrastructure.codexloop.services.interfaces.gateway_support_interface import (
    GatewaySupportInterface,
)


class GatewaySupport(GatewaySupportInterface):
    """``codex exec --json`` adapter implementing :class:`AgentGateway`."""

    _DEFAULT_TIMEOUT_S = 300.0

    _DEFAULT_MAX_LINE_BYTES = 1_048_576

    @staticmethod
    def _read_structured(path: Path) -> object | None:
        if not path.is_file():
            return None
        try:
            text = path.read_text(encoding="utf-8").strip()
        except OSError:
            return None
        if not text:
            return None
        try:
            parsed: object = json.loads(text)
        except json.JSONDecodeError:
            return text
        return parsed

    @staticmethod
    def _token_usage(usage: object | None) -> TokenUsage | None:
        if not isinstance(usage, Usage):
            return None
        return TokenUsage(
            input_tokens=usage.input_tokens or 0,
            cached_input_tokens=usage.cached_input_tokens or 0,
            output_tokens=usage.output_tokens or 0,
            reasoning_output_tokens=usage.reasoning_output_tokens or 0,
        )

    @staticmethod
    def _event_to_dict(event: Events.CodexEvent) -> Mapping[str, object]:
        """Convert a parsed CodexEvent to the dict payload the sink expects."""
        if isinstance(event, ThreadStarted):
            payload: dict[str, object] = {"type": "thread.started"}
            if event.thread_id:
                payload["thread_id"] = event.thread_id
            return payload

        if isinstance(event, TurnStarted):
            return {"type": "turn.started"}

        if isinstance(event, TurnCompleted):
            payload = {"type": "turn.completed"}
            if event.usage is not None:
                usage_dict: dict[str, object] = {}
                if event.usage.input_tokens is not None:
                    usage_dict["input_tokens"] = event.usage.input_tokens
                if event.usage.cached_input_tokens is not None:
                    usage_dict["cached_input_tokens"] = event.usage.cached_input_tokens
                if event.usage.output_tokens is not None:
                    usage_dict["output_tokens"] = event.usage.output_tokens
                if event.usage.reasoning_output_tokens is not None:
                    usage_dict["reasoning_output_tokens"] = event.usage.reasoning_output_tokens
                payload["usage"] = usage_dict
            return payload

        if isinstance(event, TurnFailed):
            payload = {"type": "turn.failed"}
            if event.error is not None:
                error_dict: dict[str, object] = {}
                if event.error.code is not None:
                    error_dict["code"] = event.error.code
                if event.error.type is not None:
                    error_dict["type"] = event.error.type
                if event.error.message is not None:
                    error_dict["message"] = event.error.message
                if event.error.status is not None:
                    error_dict["status"] = event.error.status
                payload["error"] = error_dict
            return payload

        if isinstance(event, ItemStarted):
            payload = {"type": "item.started"}
            if event.item is not None:
                payload["item"] = dict(event.item)
            return payload

        if isinstance(event, ItemCompleted):
            payload = {"type": "item.completed"}
            if event.item is not None:
                payload["item"] = dict(event.item)
            return payload

        if isinstance(event, RateLimitsUpdated):
            payload = {"type": "rate_limits.updated"}
            if event.plan_windows is not None:
                windows_dict: dict[str, object] = {}
                if event.plan_windows.primary is not None:
                    primary: dict[str, object] = {}
                    if event.plan_windows.primary.used_percent is not None:
                        primary["used_percent"] = event.plan_windows.primary.used_percent
                    if event.plan_windows.primary.window_minutes is not None:
                        primary["window_minutes"] = event.plan_windows.primary.window_minutes
                    if event.plan_windows.primary.resets_at is not None:
                        primary["resets_at"] = event.plan_windows.primary.resets_at.isoformat()
                    windows_dict["primary"] = primary
                if event.plan_windows.secondary is not None:
                    secondary: dict[str, object] = {}
                    if event.plan_windows.secondary.used_percent is not None:
                        secondary["used_percent"] = event.plan_windows.secondary.used_percent
                    if event.plan_windows.secondary.window_minutes is not None:
                        secondary["window_minutes"] = event.plan_windows.secondary.window_minutes
                    if event.plan_windows.secondary.resets_at is not None:
                        secondary["resets_at"] = event.plan_windows.secondary.resets_at.isoformat()
                    windows_dict["secondary"] = secondary
                if event.plan_windows.plan_type is not None:
                    windows_dict["plan_type"] = event.plan_windows.plan_type
                if event.plan_windows.limit_reached is not None:
                    windows_dict["rate_limit_reached_type"] = event.plan_windows.limit_reached
                payload["rate_limits"] = windows_dict
            return payload

        if isinstance(event, ErrorEvent):
            payload = {"type": "error"}
            if event.error is not None:
                error_dict = {}
                if event.error.code is not None:
                    error_dict["code"] = event.error.code
                if event.error.type is not None:
                    error_dict["type"] = event.error.type
                if event.error.message is not None:
                    error_dict["message"] = event.error.message
                if event.error.status is not None:
                    error_dict["status"] = event.error.status
                payload["error"] = error_dict
            return payload

        if isinstance(event, UnknownEvent):
            # Emit unknown events as-is with their original type string
            return {"type": event.type}

        # Should never reach here given the exhaustive isinstance chain above
        raise AssertionError(
            f"unreachable: unexpected CodexEvent variant {event!r}"
        )  # pragma: no cover
