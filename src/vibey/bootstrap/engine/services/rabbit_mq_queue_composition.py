# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Builds the RabbitMQ queue (ADR-0044) over the database an app already opened."""

from collections.abc import Callable
from typing import cast

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.repository_telemetry_interface import (
    RepositoryTelemetryInterface,
)
from vibey.bootstrap.engine.models.queue_backend_not_configured import QueueBackendNotConfigured
from vibey.bootstrap.engine.models.rabbit_mq_queue import RabbitMqQueue
from vibey.bootstrap.engine.services.interfaces.persistence_interface import PersistenceInterface
from vibey.bootstrap.engine.services.interfaces.rabbit_mq_queue_composition_interface import (
    RabbitMqQueueCompositionInterface,
)
from vibey.bootstrap.engine.services.rabbit_mq_job_wakeup_opener import RabbitMqJobWakeupOpener
from vibey.domain.engine.services.dispatch_miss_policy import DispatchMissPolicy
from vibey.domain.engine.services.queue_names import QueueNames
from vibey.domain.engine.services.wait_tier_plan import WaitTierPlan
from vibey.infrastructure.bootstrap.models.amqp_settings import AmqpSettings
from vibey.infrastructure.bootstrap.services.amqp_client import AmqpClient
from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
    AmqpClientInterface,
)
from vibey.infrastructure.engine.models.queue_backend_settings import QueueBackendSettings
from vibey.infrastructure.engine.repositories.dispatch_outbox_writer import DispatchOutboxWriter
from vibey.infrastructure.engine.repositories.dispatching_job_records import (
    DispatchingJobRecords,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_queue_reap_store_interface import (
    PostgresQueueReapStoreInterface,
)
from vibey.infrastructure.engine.repositories.ledgered_dispatch_outbox_writer import (
    LedgeredDispatchOutboxWriter,
)
from vibey.infrastructure.engine.repositories.postgres_human_gate_repository import (
    PostgresHumanGateRepository,
)
from vibey.infrastructure.engine.repositories.rabbit_mq_job_repository import (
    RabbitMqJobRepository,
)
from vibey.infrastructure.engine.services.dispatch_publisher import DispatchPublisher
from vibey.infrastructure.engine.services.dispatch_relay import DispatchRelay
from vibey.infrastructure.engine.services.project_deliveries import ProjectDeliveries
from vibey.infrastructure.engine.services.queue_backend_resolver import QueueBackendResolver
from vibey.infrastructure.engine.services.rabbit_mq_job_topology import RabbitMqJobTopology
from vibey.infrastructure.engine.services.rabbit_mq_job_wakeup import RabbitMqJobWakeup
from vibey.infrastructure.engine.services.rabbit_mq_queue_consumer_control import (
    RabbitMqQueueConsumerControl,
)
from vibey.infrastructure.engine.services.structlog_app_logger import StructlogAppLogger


class RabbitMqQueueComposition(RabbitMqQueueCompositionInterface):
    def __init__(
        self,
        settings: QueueBackendSettings,
        *,
        clock: ClockInterface,
        client_factory: Callable[[AmqpSettings], AmqpClientInterface] = AmqpClient,
    ) -> None:
        """Raises before anything is opened when there is no broker URL."""
        if not settings.amqp_url:
            raise QueueBackendNotConfigured()
        self._settings = settings
        self._clock = clock
        self._client_factory = client_factory

    def compose(
        self, store: PersistenceInterface, telemetry: RepositoryTelemetryInterface
    ) -> RabbitMqQueue:
        """No connection is made here: the client connects on first use."""
        settings = self._settings
        client = self._client_factory(
            AmqpSettings(url=QueueBackendResolver().connection_url(settings))
        )
        names = QueueNames(settings.prefix)
        topology = RabbitMqJobTopology(client, names, settings.rabbitmq)
        writer = LedgeredDispatchOutboxWriter(DispatchOutboxWriter())
        records = DispatchingJobRecords(
            store.orm,
            writer=writer,
            reaper=cast(PostgresQueueReapStoreInterface, store.queue_reap_store),
            telemetry=telemetry,
        )
        publisher = DispatchPublisher(
            client,
            names,
            topology,
            WaitTierPlan(settings.rabbitmq.wait_tiers_seconds),
            self._clock,
        )
        logger = StructlogAppLogger(owner="queue")
        deliveries = ProjectDeliveries(client, topology)
        jobs = RabbitMqJobRepository(
            records=records,
            relay=DispatchRelay(store.orm, publisher, records, settings.rabbitmq, logger),
            deliveries=deliveries,
            policy=DispatchMissPolicy(),
            client=client,
            names=names,
            settings=settings.rabbitmq,
            clock=self._clock,
            logger=logger,
        )
        return RabbitMqQueue(
            jobs=jobs,
            gates=PostgresHumanGateRepository(
                store.orm, telemetry=telemetry, dispatch_writer=writer
            ),
            wakeup=RabbitMqJobWakeupOpener(RabbitMqJobWakeup(deliveries)),
            consumer=RabbitMqQueueConsumerControl(deliveries, jobs),
            client=client,
        )
