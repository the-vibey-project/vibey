# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Sizes and drains the broker consumer behind the job repository."""

from vibey.infrastructure.engine.repositories.interfaces.rabbit_mq_job_repository_interface import (
    RabbitMqJobRepositoryInterface,
)
from vibey.infrastructure.engine.services.interfaces.project_deliveries_interface import (
    ProjectDeliveriesInterface,
)
from vibey.infrastructure.engine.services.interfaces.rabbit_mq_queue_consumer_control_interface import (
    RabbitMqQueueConsumerControlInterface,
)


class RabbitMqQueueConsumerControl(RabbitMqQueueConsumerControlInterface):
    def __init__(
        self, deliveries: ProjectDeliveriesInterface, jobs: RabbitMqJobRepositoryInterface
    ) -> None:
        self._deliveries = deliveries
        self._jobs = jobs

    def set_prefetch(self, n: int) -> None:
        self._deliveries.set_prefetch(n)

    async def drain(self) -> int:
        return await self._jobs.stop()
