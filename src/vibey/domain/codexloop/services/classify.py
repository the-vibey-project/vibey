# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from datetime import datetime, timedelta

from vibey.domain.codexloop.models.auth_failed import AuthFailed
from vibey.domain.codexloop.models.available import Available
from vibey.domain.codexloop.models.error_class import ErrorClass
from vibey.domain.codexloop.models.plan_windows import PlanWindows
from vibey.domain.codexloop.models.quota_exhausted import QuotaExhausted
from vibey.domain.codexloop.models.throttle_exhausted import ThrottleExhausted
from vibey.domain.codexloop.models.transient_backend_error import TransientBackendError
from vibey.domain.codexloop.models.turn_signals import TurnSignals
from vibey.domain.codexloop.models.window_exhausted import WindowExhausted
from vibey.domain.codexloop.services.codexloop_capacity import CodexloopCapacity
from vibey.domain.codexloop.services.error_codes import ErrorCodes
from vibey.domain.codexloop.services.interfaces.classify_interface import ClassifyInterface


class Classify(ClassifyInterface):
    """Classify TurnSignals into a CapacityState (body first, status second)."""

    @staticmethod
    def classify(signals: TurnSignals) -> CodexloopCapacity.CapacityState:
        """Map turn signals to a capacity state using the documented ladder.

        Completion claims, Retry-After headers, and high ``used_percent`` never
        outrank a body-level billing or auth marker. HTTP 429 is consulted only
        after ``error.code`` / ``error.type``.
        """
        code_cls = ErrorCodes.classify_code(signals.error_code, None)
        type_cls = ErrorCodes.classify_code(None, signals.error_type)
        status = signals.http_status

        if Classify._has(ErrorClass.AUTH, code_cls, type_cls) or status == 401:
            return AuthFailed(reason=Classify._reason(signals, ErrorClass.AUTH, "unauthorized"))

        if Classify._has(ErrorClass.QUOTA, code_cls, type_cls):
            return QuotaExhausted(reason=Classify._reason(signals, ErrorClass.QUOTA, "quota"))

        if Classify._has(ErrorClass.WINDOW, code_cls, type_cls):
            resets_at, window = Classify._window_from_plan(signals.plan_windows)
            return WindowExhausted(resets_at=resets_at, window=window)

        if Classify._has(ErrorClass.THROTTLE, code_cls, type_cls):
            return ThrottleExhausted(
                retry_after=Classify._retry_after(signals.retry_after_s),
                aggressive=Classify._is_slow_down(signals),
            )

        if Classify._has(ErrorClass.TRANSIENT, code_cls, type_cls):
            return TransientBackendError(retry_after=Classify._retry_after(signals.retry_after_s))

        if Classify._has(ErrorClass.FATAL, code_cls, type_cls):
            return Available(plan_windows=signals.plan_windows)

        if status is not None and 500 <= status <= 599:
            return TransientBackendError(retry_after=Classify._retry_after(signals.retry_after_s))

        if status == 429:
            return WindowExhausted(resets_at=None, window="unknown")

        return Available(plan_windows=signals.plan_windows)

    @staticmethod
    def _has(target: ErrorClass, code_cls: ErrorClass, type_cls: ErrorClass) -> bool:
        return target is code_cls or target is type_cls

    @staticmethod
    def _reason(signals: TurnSignals, wanted: ErrorClass, fallback: str) -> str:
        if (
            ErrorCodes.classify_code(signals.error_code, None) is wanted
            and signals.error_code is not None
        ):
            return signals.error_code
        if (
            ErrorCodes.classify_code(None, signals.error_type) is wanted
            and signals.error_type is not None
        ):
            return signals.error_type
        if signals.error_code is not None:
            return signals.error_code
        if signals.error_type is not None:
            return signals.error_type
        return fallback

    @staticmethod
    def _retry_after(seconds: float | None) -> timedelta | None:
        if seconds is None:
            return None
        return timedelta(seconds=seconds)

    @staticmethod
    def _is_slow_down(signals: TurnSignals) -> bool:
        return signals.error_code == "slow_down" or signals.error_type == "slow_down"

    @staticmethod
    def _window_from_plan(plan: PlanWindows | None) -> tuple[datetime | None, str]:
        if plan is None:
            return None, "unknown"
        primary = plan.primary
        if primary is not None and primary.resets_at is not None:
            return primary.resets_at, "five_hour"
        secondary = plan.secondary
        if secondary is not None and secondary.resets_at is not None:
            return secondary.resets_at, "weekly"
        return None, "unknown"
