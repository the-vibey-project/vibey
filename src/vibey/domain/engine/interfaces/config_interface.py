# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Contracts for the project notification, telemetry, queue and design configuration values."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Mapping

    from vibey.domain.engine.design_default_scope import DefaultScope
    from vibey.domain.engine.gate_notice import ReminderSchedule
    from vibey.domain.engine.queue_reap import BrokerPolicy, ReapThresholds
    from vibey.domain.engine.research_gap import ResearchOnUnavailable


@runtime_checkable
class NotificationWebhookConfigInterface(Protocol):
    @property
    def url(self) -> str: ...

    @property
    def secret(self) -> str | None: ...


@runtime_checkable
class NotificationsConfigInterface(Protocol):
    @property
    def enabled(self) -> bool: ...

    @property
    def webhooks(self) -> tuple[NotificationWebhookConfigInterface, ...]: ...

    @property
    def messaging(self) -> bool: ...

    @property
    def email_to(self) -> tuple[str, ...]: ...

    @property
    def sms_to(self) -> tuple[str, ...]: ...

    @property
    def remind_after_seconds(self) -> int: ...

    @property
    def remind_every_seconds(self) -> int: ...

    @property
    def max_reminders(self) -> int: ...

    @property
    def sweep_interval_seconds(self) -> int: ...

    def reminders(self) -> ReminderSchedule:
        """The schedule a waiting gate is reminded on."""
        ...


@runtime_checkable
class SurfacesConfigInterface(Protocol):
    @property
    def adapter_timeout_seconds(self) -> int: ...


@runtime_checkable
class TelemetryConfigInterface(Protocol):
    @property
    def enabled(self) -> bool: ...

    @property
    def export_path(self) -> str | None: ...

    @property
    def max_spans(self) -> int: ...

    @property
    def max_samples(self) -> int: ...


@runtime_checkable
class QueuePriorityConfigInterface(Protocol):
    """`[queue.priority]` (ADR-0054)."""

    @property
    def sources(self) -> tuple[str, ...]:
        """The declared sources besides the operator, as written, in order."""
        ...


@runtime_checkable
class QueueReapConfigInterface(Protocol):
    """`[queue.reap]` (ADR-0056)."""

    @property
    def enabled(self) -> bool: ...

    @property
    def interval_seconds(self) -> int: ...

    @property
    def dead_letter_peek_limit(self) -> int: ...

    def thresholds(self) -> ReapThresholds: ...

    def broker_policy(self) -> BrokerPolicy: ...


@runtime_checkable
class QueueDefectConfigInterface(Protocol):
    """`[queue.defect]`."""

    @property
    def identical_failures(self) -> int:
        """How many consecutive identical failures make a defect; 0 is off."""
        ...


@runtime_checkable
class QueueRabbitMqConfigInterface(Protocol):
    """`[queue.rabbitmq]`."""

    @property
    def delivery_limit(self) -> int: ...

    @property
    def consumer_timeout_seconds(self) -> int: ...

    @property
    def wait_tiers_seconds(self) -> tuple[int, ...]: ...

    @property
    def reconcile_interval_seconds(self) -> int: ...

    @property
    def redispatch_after_seconds(self) -> int: ...

    @property
    def first_claim_wait_seconds(self) -> float: ...

    @property
    def relay_reclaim_seconds(self) -> int: ...

    @property
    def relay_batch(self) -> int: ...

    @property
    def relay_flush_batch(self) -> int: ...

    @property
    def sweep_batch(self) -> int: ...

    @property
    def dead_drain_batch(self) -> int: ...


@runtime_checkable
class QueueConfigInterface(Protocol):
    """`[queue]`."""

    @property
    def priority(self) -> QueuePriorityConfigInterface: ...

    @property
    def reap(self) -> QueueReapConfigInterface: ...

    @property
    def defect(self) -> QueueDefectConfigInterface: ...

    @property
    def backend(self) -> str:
        """`postgres` or `rabbitmq`."""
        ...

    @property
    def rabbitmq(self) -> QueueRabbitMqConfigInterface: ...


@runtime_checkable
class DesignInterviewConfigInterface(Protocol):
    """`[design.interview]`."""

    @property
    def default_scope(self) -> DefaultScope: ...


@runtime_checkable
class DesignResearchConfigInterface(Protocol):
    """`[design.research]`."""

    @property
    def on_unavailable(self) -> ResearchOnUnavailable:
        """`gate` parks for a person; `record_gap` records the topic as not researched."""
        ...


@runtime_checkable
class DesignConfigInterface(Protocol):
    """`[design]`."""

    @property
    def interview(self) -> DesignInterviewConfigInterface: ...

    @property
    def research(self) -> DesignResearchConfigInterface: ...


@runtime_checkable
class BuildSlicingConfigInterface(Protocol):
    """`[build.slicing]` (ADR-0092)."""

    @property
    def max_children(self) -> int:
        """The most children one group holds before the plan gains the next layer out."""
        ...


@runtime_checkable
class BuildConfigInterface(Protocol):
    """`[build]`."""

    @property
    def slicing(self) -> BuildSlicingConfigInterface: ...


@runtime_checkable
class EngineDispatchConfigInterface(Protocol):
    """`[engines]`'s dispatch keys (ADR-0079). A plain value: `from_data` builds it."""

    @property
    def mode(self) -> str:
        """`singleton`, `hybrid` or `auto`."""
        ...

    @property
    def overflow_after_seconds(self) -> int: ...

    @property
    def paid_daily_cap(self) -> int:
        """Paid overflows a project may record per UTC day. Never a way to uncap."""
        ...

    @property
    def slot_poll_seconds(self) -> int: ...

    @property
    def slots(self) -> Mapping[str, int]: ...

    @property
    def auto_window_hours(self) -> int: ...

    @property
    def auto_min_sessions(self) -> int: ...

    @property
    def auto_min_contention(self) -> float: ...

    @property
    def auto_max_age_hours(self) -> int: ...
