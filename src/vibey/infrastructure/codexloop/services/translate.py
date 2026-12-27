# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import datetime
from typing import assert_never

from vibey.domain.codexloop.models.plan_windows import PlanWindows
from vibey.domain.codexloop.models.turn_signals import TurnSignals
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
from vibey.infrastructure.codexloop.services.events import Events
from vibey.infrastructure.codexloop.services.interfaces.translate_interface import (
    TranslateInterface,
)


class Translate(TranslateInterface):
    """JSONL events + process result → TurnSignals."""

    @staticmethod
    def to_turn_signals(
        events: Iterable[Events.CodexEvent | None],
        *,
        exit_code: int,
        stderr_tail: str,
        now: datetime,
    ) -> TurnSignals:
        """Fold a parsed event stream plus process result into classification signals.

        ``exit_code`` and ``stderr_tail`` are always taken from the process result so a
        malformed or truncated JSONL stream still yields a classifiable outcome.
        """
        _ = now
        error_code: str | None = None
        error_type: str | None = None
        http_status: int | None = None
        retry_after_s: float | None = None
        plan_windows: PlanWindows | None = None
        completed = False
        failed = False
        final_message: str | None = None
        usage: object | None = None

        for event in events:
            if event is None:
                continue
            match event:
                case TurnCompleted(usage=turn_usage):
                    completed = True
                    usage = turn_usage
                case TurnFailed(error=error):
                    failed = True
                    error_code, error_type, http_status, retry_after_s = Translate._merge_error(
                        error, error_code, error_type, http_status, retry_after_s
                    )
                case ErrorEvent(error=error):
                    error_code, error_type, http_status, retry_after_s = Translate._merge_error(
                        error, error_code, error_type, http_status, retry_after_s
                    )
                case RateLimitsUpdated(plan_windows=windows):
                    if windows is not None:
                        plan_windows = windows
                case ItemCompleted(item=item):
                    text = Translate._agent_message_text(item)
                    if text is not None:
                        final_message = text
                case ThreadStarted() | TurnStarted() | ItemStarted() | UnknownEvent():
                    continue
                case _:  # pragma: no cover — exhaustive CodexEvent union
                    assert_never(event)

        return TurnSignals(
            error_code=error_code,
            error_type=error_type,
            http_status=http_status,
            retry_after_s=retry_after_s,
            plan_windows=plan_windows,
            completed=completed,
            failed=failed,
            final_message=final_message,
            usage=usage,
            exit_code=exit_code,
            stderr_tail=stderr_tail,
        )

    @staticmethod
    def _merge_error(
        error: ErrorPayload | None,
        error_code: str | None,
        error_type: str | None,
        http_status: int | None,
        retry_after_s: float | None,
    ) -> tuple[str | None, str | None, int | None, float | None]:
        if error is None:
            return error_code, error_type, http_status, retry_after_s
        extra = getattr(error, "retry_after_s", None)
        if isinstance(extra, int | float) and not isinstance(extra, bool):
            retry_after_s = float(extra)
        return (
            error.code if error.code is not None else error_code,
            error.type if error.type is not None else error_type,
            error.status if error.status is not None else http_status,
            retry_after_s,
        )

    @staticmethod
    def _agent_message_text(item: Mapping[str, object] | None) -> str | None:
        if item is None:
            return None
        if item.get("type") != "agent_message":
            return None
        text = item.get("text")
        if isinstance(text, str):
            return text
        return None
