# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The push is the wakeup: what `LISTEN vibey_job_ready` is to PostgreSQL (ADR-0044 section 11)."""

from __future__ import annotations

from datetime import timedelta
from uuid import UUID

from vibey.infrastructure.engine.services.interfaces.project_deliveries_interface import (
    ProjectDeliveriesInterface,
)
from vibey.infrastructure.engine.services.interfaces.rabbit_mq_job_wakeup_interface import (
    RabbitMqJobWakeupInterface,
)


class RabbitMqJobWakeup(RabbitMqJobWakeupInterface):
    """Wakes a worker when a delivery for its project is buffered."""

    def __init__(self, deliveries: ProjectDeliveriesInterface) -> None:
        self._deliveries = deliveries

    async def wait_for_job_ready(self, project_id: UUID | None, *, timeout: timedelta) -> bool:
        if project_id is None:
            raise ValueError("the broker wakeup serves one project; it cannot wait on all of them")
        await self._deliveries.ensure_started(project_id)
        return await self._deliveries.wait_buffered(timeout)
