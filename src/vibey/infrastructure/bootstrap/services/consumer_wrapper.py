# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import contextlib
import json
import logging
from collections.abc import Callable
from typing import Any

from vibey.infrastructure.bootstrap.contracts.message_schema import MessageSchema
from vibey.infrastructure.bootstrap.models.invalid_message_error import InvalidMessageError
from vibey.infrastructure.bootstrap.services.correlation_filter import CorrelationFilter
from vibey.infrastructure.bootstrap.services.counters import Counters
from vibey.infrastructure.bootstrap.services.exceptions import Exceptions
from vibey.infrastructure.bootstrap.services.heartbeat import Heartbeat
from vibey.infrastructure.bootstrap.services.interfaces.consumer_wrapper_interface import (
    ConsumerWrapperInterface,
)
from vibey.infrastructure.bootstrap.services.interfaces.message_processor_interface import (
    MessageProcessorInterface,
)
from vibey.infrastructure.bootstrap.services.interfaces.sb_receiver_protocol_interface import (
    SbReceiverProtocolInterface,
)
from vibey.infrastructure.bootstrap.services.validation import Validation


class ConsumerWrapper(ConsumerWrapperInterface):
    """End-to-end Service Bus message handler.

    Wraps the project's processor implementation with:
    - JSON parse → schema validation → correlation-scope-bound processor.process
    - Failure classification via :func:`is_unrecoverable` (dead-letter vs abandon)
    - Best-effort ``processor.notify_failure`` before dead-letter
    - ``record_message_settled`` in ``finally`` so the watchdog sees progress
    """

    _logger = logging.getLogger(__name__)

    @staticmethod
    def _msg_body(msg: Any) -> Any:
        """Extract the body bytes / str from a ServiceBusReceivedMessage."""
        body = getattr(msg, "body", None)
        if callable(body):
            try:
                body = body()
            except Exception:
                return None
        if hasattr(body, "__iter__") and not isinstance(body, (bytes, str)):
            try:
                body = b"".join(body)  # type: ignore[arg-type]
            except Exception:
                return None
        return body

    @staticmethod
    def _settle(
        receiver: SbReceiverProtocolInterface,
        msg: Any,
        *,
        action: str,
        reason: str | None = None,
        description: str | None = None,
        alert: Callable[..., None] | None = None,
    ) -> None:
        """Dispatch to the correct receiver method. Catches lock-lost-style errors."""
        try:
            if action == "complete":
                receiver.complete_message(msg)
            elif action == "abandon":
                receiver.abandon_message(msg)
            elif action == "dead_letter":
                receiver.dead_letter_message(
                    msg,
                    reason=reason or "unspecified",
                    error_description=(description or "")[:200],
                )
            else:
                raise ValueError(f"unknown settle action {action!r}")
        except Exception as exc:
            ConsumerWrapper._logger.warning(
                "sb._settle: %s raised %s (lock likely lost)",
                action,
                type(exc).__name__,
                extra={"action": action, "exception_type": type(exc).__name__},
            )
            try:
                from vibey.infrastructure.bootstrap.models.alert_severity import AlertSeverity
                from vibey.infrastructure.bootstrap.services.dispatcher import Dispatcher

                (alert or Dispatcher.alert_dev_team)(
                    AlertSeverity.WARN,
                    subject=f"Service Bus {action} raised: {type(exc).__name__}",
                    context={"action": action, "error": str(exc)[:300]},
                    dedup_key=f"sb._settle:{action}:{type(exc).__name__}",
                )
            except Exception:
                pass

    @staticmethod
    def handle_message(
        receiver: SbReceiverProtocolInterface,
        msg: Any,
        processor: MessageProcessorInterface,
        *,
        schema: MessageSchema | None = None,
        correlation_field: str = "correlation_id",
        extra_correlation_fields: tuple[str, ...] = (),
        source: str = "consumer",
        lock_renewer: Any | None = None,
        counter_namespace: str = "sb",
        alert: Callable[..., None] | None = None,
    ) -> tuple[bool, bool]:
        """Handle one received message end-to-end.

        Returns ``(processed: bool, failed: bool)``.
        """
        try:
            if lock_renewer is not None:
                try:
                    lock_renewer.register_message(receiver, msg, max_lock_renewal_duration=3600)
                except Exception:
                    ConsumerWrapper._logger.warning(
                        "lock_renewer registration failed", exc_info=True
                    )

            # 1. Parse JSON body
            raw = ConsumerWrapper._msg_body(msg)
            try:
                if isinstance(raw, bytes):
                    payload = json.loads(raw.decode("utf-8"))
                elif isinstance(raw, str):
                    payload = json.loads(raw)
                else:
                    raise InvalidMessageError(f"unsupported body type: {type(raw).__name__}")
            except (json.JSONDecodeError, UnicodeDecodeError, InvalidMessageError) as exc:
                Counters.bump_counter(f"{counter_namespace}.dead_lettered")
                ConsumerWrapper._settle(
                    receiver,
                    msg,
                    action="dead_letter",
                    reason="invalid_json",
                    description=str(exc)[:200],
                    alert=alert,
                )
                return False, True

            # 2. Schema validation
            if schema is not None:
                try:
                    payload = Validation.validate_message(payload, schema)
                except InvalidMessageError as exc:
                    Counters.bump_counter(f"{counter_namespace}.dead_lettered")
                    ConsumerWrapper._settle(
                        receiver,
                        msg,
                        action="dead_letter",
                        reason=type(exc).__name__,
                        description=str(exc)[:200],
                        alert=alert,
                    )
                    return False, True

            # 3. Correlation context + processor invocation
            fields: dict[str, str] = {}
            for name in extra_correlation_fields:
                value = payload.get(name)
                if isinstance(value, str) and value:
                    fields[name] = value
            cid = payload.get(correlation_field) if isinstance(payload, dict) else None

            with CorrelationFilter.correlation_scope(
                cid if isinstance(cid, str) and cid else None, **fields
            ):
                try:
                    processor.process(payload)
                except BaseException as exc:
                    if Exceptions.is_unrecoverable(exc):
                        Counters.bump_counter(f"{counter_namespace}.dead_lettered")
                        try:
                            processor.notify_failure(payload, exc)  # type: ignore[arg-type]
                        except Exception:
                            ConsumerWrapper._logger.exception(
                                "processor.notify_failure raised — proceeding with dead-letter"
                            )
                        ConsumerWrapper._settle(
                            receiver,
                            msg,
                            action="dead_letter",
                            reason=type(exc).__name__,
                            description=str(exc)[:200],
                            alert=alert,
                        )
                        try:
                            from vibey.infrastructure.bootstrap.models.alert_severity import (
                                AlertSeverity,
                            )
                            from vibey.infrastructure.bootstrap.services.dispatcher import (
                                Dispatcher,
                            )

                            (alert or Dispatcher.alert_dev_team)(
                                AlertSeverity.ERROR,
                                subject=(f"SB dead-lettered ({source}): {type(exc).__name__}"),
                                context={
                                    "exception_type": type(exc).__name__,
                                    "error": str(exc)[:300],
                                },
                                dedup_key=f"sb.dead_lettered:{type(exc).__name__}",
                            )
                        except Exception:
                            pass
                        return False, True

                    # Transient: abandon
                    Counters.bump_counter(f"{counter_namespace}.abandoned")
                    ConsumerWrapper._settle(receiver, msg, action="abandon", alert=alert)
                    try:
                        from vibey.infrastructure.bootstrap.models.alert_severity import (
                            AlertSeverity,
                        )
                        from vibey.infrastructure.bootstrap.services.dispatcher import Dispatcher

                        (alert or Dispatcher.alert_dev_team)(
                            AlertSeverity.ERROR,
                            subject=(f"SB abandoned ({source}): {type(exc).__name__}"),
                            context={
                                "exception_type": type(exc).__name__,
                                "error": str(exc)[:300],
                            },
                            dedup_key=f"sb.abandoned:{type(exc).__name__}",
                        )
                    except Exception:
                        pass
                    return False, True

                # 4. Success
                Counters.bump_counter(f"{counter_namespace}.completed")
                ConsumerWrapper._settle(receiver, msg, action="complete", alert=alert)
                return True, False
        finally:
            if lock_renewer is not None:
                with contextlib.suppress(Exception):
                    lock_renewer.close()
            Heartbeat.record_message_settled()
