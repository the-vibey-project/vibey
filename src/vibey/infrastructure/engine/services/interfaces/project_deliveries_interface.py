# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ProjectDeliveries` offers: the signatures of its public methods."""

from datetime import timedelta
from typing import Protocol, runtime_checkable
from uuid import UUID

from vibey.infrastructure.bootstrap.services.interfaces.amqp_delivery_interface import (
    AmqpDeliveryInterface,
)


@runtime_checkable
class ProjectDeliveriesInterface(Protocol):
    def set_prefetch(self, n: int) -> None:
        """Set how many deliveries may be unsettled; only before the consumer starts."""
        ...

    async def ensure_started(self, project_id: UUID) -> None:
        """Consume this project's queue, once per instance; a second project raises."""
        ...

    def next_buffered(self) -> AmqpDeliveryInterface | None:
        """Take the next buffered delivery without waiting, or None."""
        ...

    async def wait_buffered(self, timeout: timedelta) -> bool:
        """True when a delivery is buffered within `timeout`, False otherwise."""
        ...

    def hold(self, job_id: UUID, delivery: AmqpDeliveryInterface) -> None:
        """Record the delivery as the job's broker lease."""
        ...

    async def settle_held(self, job_id: UUID) -> bool:
        """Ack what is held for the job; False when nothing is."""
        ...

    async def stop(self) -> int:
        """Cancel the consumer and requeue the buffered deliveries; held ones stay."""
        ...
