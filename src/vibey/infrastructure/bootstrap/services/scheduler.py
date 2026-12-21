# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import logging
from typing import Any

from vibey.infrastructure.bootstrap.services.decorators import Decorators
from vibey.infrastructure.bootstrap.services.interfaces.scheduler_interface import (
    SchedulerInterface,
)


class Scheduler(SchedulerInterface):
    """NCRONTAB → APScheduler CronTrigger parser.

    Requires the ``scheduler`` extra (``apscheduler``). Falls back to
    ``CronTrigger(minute='*/15')`` on any parse failure — apps prefer "runs less
    often than expected" over "fails to start" for non-critical schedules.
    """

    _logger = logging.getLogger(__name__)

    _DEFAULT_TRIGGER_SPEC: dict[str, str] = {"minute": "*/15"}

    @staticmethod
    def _default_trigger() -> Any:
        from apscheduler.triggers.cron import CronTrigger  # type: ignore[import-not-found]

        return CronTrigger(**Scheduler._DEFAULT_TRIGGER_SPEC)

    @staticmethod
    @Decorators.traced(operation="scheduler.parse_cron_trigger")
    def parse_cron_trigger(expr: str) -> Any:
        """Parse a 5- or 6-field NCRONTAB into a CronTrigger.

        Empty/whitespace input returns the default ``minute='*/15'`` trigger.
        """
        try:
            from apscheduler.triggers.cron import CronTrigger  # type: ignore[import-not-found]
        except ImportError as exc:
            raise ImportError(
                "parse_cron_trigger requires the scheduler dependencies: "
                "pip install 'vibey[bootstrap-all]'"
            ) from exc

        try:
            stripped = (expr or "").strip()
            if not stripped:
                return CronTrigger(**Scheduler._DEFAULT_TRIGGER_SPEC)
            fields = stripped.split()
            if len(fields) == 6:
                second, minute, hour, day, month, day_of_week = fields
                return CronTrigger(
                    second=second,
                    minute=minute,
                    hour=hour,
                    day=day,
                    month=month,
                    day_of_week=day_of_week,
                )
            if len(fields) == 5:
                return CronTrigger.from_crontab(stripped)
            raise ValueError(f"unsupported cron field count: {len(fields)}")
        except Exception as exc:  # noqa: BLE001
            Scheduler._logger.warning(
                "scheduler: failed to parse cron expression, using default",
                extra={"expr": expr, "exception_type": type(exc).__name__},
            )
            try:
                from vibey.infrastructure.bootstrap.models.alert_severity import AlertSeverity
                from vibey.infrastructure.bootstrap.services.dispatcher import Dispatcher

                Dispatcher.alert_dev_team(
                    AlertSeverity.WARN,
                    subject=f"Failed to parse cron expression: {type(exc).__name__}",
                    context={"expr": expr, "error": str(exc)[:300]},
                    dedup_key=f"scheduler.parse_cron_trigger:{type(exc).__name__}",
                )
            except Exception:
                pass
            return CronTrigger(**Scheduler._DEFAULT_TRIGGER_SPEC)
