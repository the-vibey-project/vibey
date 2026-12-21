# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import asyncio
import contextlib
import functools
import logging
import os
import sys
import time
import traceback
from collections import deque
from typing import Any

from vibey.infrastructure.bootstrap.models._dispatcher_state import _DispatcherState
from vibey.infrastructure.bootstrap.models.alert_record import AlertRecord
from vibey.infrastructure.bootstrap.models.alert_severity import AlertSeverity
from vibey.infrastructure.bootstrap.services.bootstrap_render import BootstrapRender
from vibey.infrastructure.bootstrap.services.counters import Counters
from vibey.infrastructure.bootstrap.services.escalation import Escalation
from vibey.infrastructure.bootstrap.services.interfaces.alert_sender_interface import (
    AlertSenderInterface,
)
from vibey.infrastructure.bootstrap.services.interfaces.dispatcher_interface import (
    DispatcherInterface,
)


class Dispatcher(DispatcherInterface):
    """Tiered alert dispatcher: WARN (log-only), ERROR (digest + escalation), CRITICAL (email).

    Best-effort end-to-end. Every public call is wrapped — alerts are the last
    line of defense for an incident, not a new failure mode.
    """

    @classmethod
    @functools.cache
    def _state_instance(cls) -> _DispatcherState:
        return _DispatcherState()

    _DEDUP_MAX_ENTRIES = 1024

    _ERROR_HISTORY_MAXLEN = 64

    _logger = logging.getLogger(__name__)

    @staticmethod
    def _dedup_window() -> float:
        try:
            return float(os.environ.get("ALERT_DEDUP_WINDOW_SECONDS", "600"))
        except ValueError:
            return 600.0

    @staticmethod
    def _max_per_hour() -> int:
        try:
            return int(os.environ.get("ALERT_MAX_PER_HOUR", "30"))
        except ValueError:
            return 30

    @staticmethod
    def _escalation_threshold() -> int:
        try:
            return int(os.environ.get("ALERT_ESCALATE_AFTER", "5"))
        except ValueError:
            return 5

    @staticmethod
    def _escalation_window() -> float:
        try:
            return float(os.environ.get("ALERT_ESCALATE_WINDOW_SECONDS", "900"))
        except ValueError:
            return 900.0

    @staticmethod
    def _alerts_enabled() -> bool:
        raw = os.environ.get("DEV_ALERTS_ENABLED", "true").strip().lower()
        return raw in {"1", "true", "yes", "on"}

    @staticmethod
    def _parse_recipients() -> list[str]:
        raw = os.environ.get("DEV_ALERT_RECIPIENTS", "")
        return [r.strip() for r in raw.split(",") if r.strip()]

    @staticmethod
    def _subject_prefix() -> str:
        return os.environ.get("ALERT_CRITICAL_SUBJECT_PREFIX", "[CRITICAL] ")

    @staticmethod
    def register_dispatcher(
        sender: AlertSenderInterface,
        recipients: list[str] | None = None,
    ) -> None:
        """Wire the alerts module to a live sender. Idempotent."""
        with Dispatcher._state_instance().lock:
            Dispatcher._state_instance().sender = sender
            Dispatcher._state_instance().recipients = (
                list(recipients) if recipients is not None else Dispatcher._parse_recipients()
            )

    @staticmethod
    def alert_dev_team(
        severity: AlertSeverity | str,
        subject: str,
        context: dict[str, Any] | None = None,
        dedup_key: str | None = None,
    ) -> None:
        """Emit a tiered alert. Best-effort — never raises."""
        try:
            # AlertSeverity subclasses str, so it must be tested for FIRST — an
            # ``isinstance(severity, str)`` check matches the enum too, which left the
            # non-string branch unreachable.
            if isinstance(severity, AlertSeverity):
                sev = severity
            else:
                try:
                    sev = AlertSeverity(severity)
                except ValueError:
                    sev = AlertSeverity.ERROR
            ctx = dict(context) if context else {}
            key = dedup_key if dedup_key else subject
            now = time.monotonic()

            with Dispatcher._state_instance().lock:
                existing = Dispatcher._state_instance().dedup.get(key)
                if (
                    existing is not None
                    and (now - existing.first_seen) <= Dispatcher._dedup_window()
                ):
                    existing.count += 1
                    existing.last_seen = now
                    for k, v in ctx.items():
                        existing.context.setdefault(k, v)
                    Dispatcher._logger.debug(
                        "alerts: deduped",
                        extra={"operation": "alerts.alert_dev_team", "dedup_key": key},
                    )
                    return
                rec = AlertRecord(
                    severity=sev,
                    subject=subject,
                    context=ctx,
                    dedup_key=key,
                    first_seen=now,
                    last_seen=now,
                )
                Dispatcher._state_instance().dedup[key] = rec
                if len(Dispatcher._state_instance().dedup) > Dispatcher._DEDUP_MAX_ENTRIES:
                    cutoff = now - Dispatcher._dedup_window()
                    Dispatcher._state_instance().dedup = {
                        k: v
                        for k, v in Dispatcher._state_instance().dedup.items()
                        if v.last_seen >= cutoff
                    }

            level_map = {
                AlertSeverity.WARN: logging.WARNING,
                AlertSeverity.ERROR: logging.ERROR,
                AlertSeverity.CRITICAL: logging.CRITICAL,
            }
            Dispatcher._logger.log(
                level_map[sev],
                "%s",
                subject,
                extra={
                    "operation": "alerts.alert_dev_team",
                    "severity": sev.value,
                    "dedup_key": key,
                    "alert_context": BootstrapRender._redact(ctx),
                },
            )

            if sev is AlertSeverity.WARN:
                Counters.bump_counter("alerts.warn")
                return

            if sev is AlertSeverity.ERROR:
                Counters.bump_counter("alerts.error")
                with Dispatcher._state_instance().lock:
                    Dispatcher._state_instance().pending_digest.append(rec)
                    history = Dispatcher._state_instance().error_history.setdefault(
                        key, deque(maxlen=Dispatcher._ERROR_HISTORY_MAXLEN)
                    )
                    escalate = Escalation.should_escalate(
                        history,
                        threshold=Dispatcher._escalation_threshold(),
                        window_seconds=Dispatcher._escalation_window(),
                    )
                if escalate:
                    Counters.bump_counter("alerts.escalated")
                    escalated = AlertRecord(
                        severity=AlertSeverity.CRITICAL,
                        subject=f"[ESCALATED] {subject}",
                        context={
                            **ctx,
                            "_escalation_count": len(history),
                            "_escalation_window_seconds": Dispatcher._escalation_window(),
                        },
                        dedup_key=f"escalated:{key}",
                        first_seen=now,
                        last_seen=now,
                    )
                    Dispatcher._send_critical(escalated)
                return

            # CRITICAL
            Counters.bump_counter("alerts.critical")
            Dispatcher._send_critical(rec)
        except Exception:  # never propagate from alerts
            with contextlib.suppress(Exception):
                Dispatcher._logger.exception("alerts: dispatch failed")

    @staticmethod
    def _send_critical(rec: AlertRecord) -> None:
        """Dispatch a CRITICAL email subject to kill-switch + rate-limit checks."""
        try:
            if not Dispatcher._alerts_enabled():
                Dispatcher._logger.warning(
                    "alerts: kill switch active (DEV_ALERTS_ENABLED=false), suppressing",
                    extra={"dedup_key": rec.dedup_key},
                )
                return

            now = time.monotonic()
            with Dispatcher._state_instance().lock:
                cutoff = now - 3600.0
                while (
                    Dispatcher._state_instance().sent_timestamps
                    and Dispatcher._state_instance().sent_timestamps[0] < cutoff
                ):
                    Dispatcher._state_instance().sent_timestamps.popleft()
                if len(Dispatcher._state_instance().sent_timestamps) >= Dispatcher._max_per_hour():
                    Dispatcher._logger.warning(
                        "alerts: rate-limit hit, folding critical into digest",
                        extra={"dedup_key": rec.dedup_key},
                    )
                    Dispatcher._state_instance().pending_digest.append(rec)
                    return
                sender = Dispatcher._state_instance().sender
                recipients = list(Dispatcher._state_instance().recipients)

            if sender is None or not recipients:
                Dispatcher._logger.warning(
                    "alerts: no dispatcher/recipients, recording only",
                    extra={"dedup_key": rec.dedup_key},
                )
                with Dispatcher._state_instance().lock:
                    Dispatcher._state_instance().pending_digest.append(rec)
                return

            body = BootstrapRender._render_alert_html(rec)
            subject = f"{Dispatcher._subject_prefix()}{rec.subject}"
            try:
                sender(recipients, subject, body)
            except Exception:
                Dispatcher._logger.exception(
                    "alerts: sender raised, folding into digest",
                    extra={"dedup_key": rec.dedup_key},
                )
                with Dispatcher._state_instance().lock:
                    Dispatcher._state_instance().pending_digest.append(rec)
                return

            with Dispatcher._state_instance().lock:
                Dispatcher._state_instance().sent_timestamps.append(now)
                rec.sent_at = now
            Counters.bump_counter("alerts.critical_emails_sent")
        except Exception:
            with contextlib.suppress(Exception):
                Dispatcher._logger.exception("alerts: _send_critical failed")

    @staticmethod
    def drain_pending_alerts() -> list[AlertRecord]:
        """Return and clear the pending-digest list. Used by daily digest builders."""
        with Dispatcher._state_instance().lock:
            out = list(Dispatcher._state_instance().pending_digest)
            Dispatcher._state_instance().pending_digest.clear()
        return out

    @staticmethod
    def install_global_exception_hooks() -> None:
        """Wire ``sys.excepthook`` and the asyncio loop exception handler to fire
        CRITICAL alerts. Always chains to the previous handlers.
        """
        previous_excepthook = sys.excepthook

        def _hook(exc_type: type, exc: BaseException, tb: Any) -> None:
            with contextlib.suppress(Exception):
                Dispatcher.alert_dev_team(
                    AlertSeverity.CRITICAL,
                    subject=f"Uncaught {exc_type.__name__}: {str(exc)[:120]}",
                    context={
                        "exception_type": exc_type.__name__,
                        "error": str(exc)[:500],
                        "traceback": "".join(traceback.format_exception(exc_type, exc, tb))[-2000:],
                    },
                    dedup_key=f"uncaught:{exc_type.__name__}",
                )
            with contextlib.suppress(Exception):
                previous_excepthook(exc_type, exc, tb)

        sys.excepthook = _hook  # type: ignore[assignment]

        def _async_handler(loop: asyncio.AbstractEventLoop, ctx: dict[str, Any]) -> None:
            try:
                exc = ctx.get("exception")
                exc_type_name = type(exc).__name__ if exc else "AsyncioError"
                msg = ctx.get("message") or (str(exc) if exc else "")
                Dispatcher.alert_dev_team(
                    AlertSeverity.CRITICAL,
                    subject=f"Asyncio uncaught {exc_type_name}: {msg[:120]}",
                    context={
                        "exception_type": exc_type_name,
                        "error": str(exc)[:500] if exc else "",
                        "message": str(msg)[:500],
                    },
                    dedup_key=f"uncaught_async:{exc_type_name}",
                )
            except Exception:
                pass
            with contextlib.suppress(Exception):
                loop.default_exception_handler(ctx)

        try:
            loop = asyncio.get_event_loop()
            loop.set_exception_handler(_async_handler)
        except RuntimeError:
            # No event loop yet — future loops will use the default handler.
            pass

    @staticmethod
    def reset_state() -> None:
        """Test-only. Refuses unless AZURE_BOOTSTRAP_ALLOW_RESET=1."""
        if os.environ.get("AZURE_BOOTSTRAP_ALLOW_RESET") != "1":
            raise RuntimeError("reset_state is test-only — set AZURE_BOOTSTRAP_ALLOW_RESET=1")
        with Dispatcher._state_instance().lock:
            Dispatcher._state_instance().sender = None
            Dispatcher._state_instance().recipients = []
            Dispatcher._state_instance().dedup.clear()
            Dispatcher._state_instance().pending_digest.clear()
            Dispatcher._state_instance().sent_timestamps.clear()
            Dispatcher._state_instance().error_history.clear()
