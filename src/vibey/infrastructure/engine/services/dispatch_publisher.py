# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Publishes a job dispatch to its project queue, or to a wait tier until it is due."""

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.domain.engine.services.correlation import Correlation
from vibey.domain.engine.services.interfaces.queue_names_interface import QueueNamesInterface
from vibey.domain.engine.services.interfaces.wait_tier_plan_interface import WaitTierPlanInterface
from vibey.domain.engine.services.job_dispatch import JobDispatch
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
    AmqpClientInterface,
)
from vibey.infrastructure.engine.services.interfaces.dispatch_publisher_interface import (
    DispatchPublisherInterface,
)
from vibey.infrastructure.engine.services.interfaces.rabbit_mq_job_topology_interface import (
    RabbitMqJobTopologyInterface,
)


class DispatchPublisher(DispatchPublisherInterface):
    """No database: the relay, and a worker re-delaying a delivery, publish through this."""

    def __init__(
        self,
        client: AmqpClientInterface,
        names: QueueNamesInterface,
        topology: RabbitMqJobTopologyInterface,
        tiers: WaitTierPlanInterface,
        clock: ClockInterface,
    ) -> None:
        self._client = client
        self._names = names
        self._topology = topology
        self._tiers = tiers
        self._clock = clock

    async def publish(self, dispatch: JobDispatch) -> None:
        """Returns once the broker confirmed it; raises `AmqpPublishError` otherwise."""
        project = dispatch.project_id
        tier = self._tiers.choose(dispatch.not_before - self._clock.now())
        await self._topology.declare_project(project)
        if tier is None:
            exchange, key = self._names.jobs_exchange(), self._names.project_key(project)
        else:
            exchange, key = self._names.wait_exchange(), self._names.wait_key(tier, project)
        await self._client.publish(
            exchange,
            key,
            JobDispatch.job_dispatch_codec().to_bytes(dispatch),
            AmqpProperties(
                message_id=dispatch.message_id,
                type="job.dispatch",
                correlation_id=str(Correlation.delivery_correlation().for_project(project)),
            ),
        )
