# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The queue backend is chosen by the environment, then the file, then the default (#364)."""

from datetime import UTC, datetime

import pytest

from tests.fakes.app import InMemoryApp, InMemoryResourcesFactory
from vibey.bootstrap.engine.models.queue_backend_not_configured import QueueBackendNotConfigured
from vibey.bootstrap.engine.services.rabbit_mq_job_wakeup_opener import RabbitMqJobWakeupOpener
from vibey.bootstrap.engine.services.rabbit_mq_queue_composition import RabbitMqQueueComposition
from vibey.domain.engine.models.bus_config import BusConfig
from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.project_config import ProjectConfig
from vibey.domain.engine.models.queue_config import QueueConfig
from vibey.domain.engine.models.surfaces_config import SurfacesConfig
from vibey.domain.engine.models.vibey_config import VibeyConfig
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.engine.models.queue_backend_settings import QueueBackendSettings
from vibey.infrastructure.engine.repositories.ledgered_dispatch_outbox_writer import (
    LedgeredDispatchOutboxWriter,
)
from vibey.infrastructure.engine.repositories.rabbit_mq_job_repository import (
    RabbitMqJobRepository,
)
from vibey.infrastructure.engine.repositories.rabbit_mq_queue_sampler import RabbitMqQueueSampler
from vibey.infrastructure.engine.services.postgres_queue_consumer_control import (
    PostgresQueueConsumerControl,
)
from vibey.infrastructure.engine.services.queue_backend_resolver import QueueBackendResolver
from vibey.infrastructure.engine.services.rabbit_mq_queue_consumer_control import (
    RabbitMqQueueConsumerControl,
)


class _Clock:
    def now(self) -> datetime:
        return datetime(2027, 1, 1, tzinfo=UTC)


def test_the_environment_wins_then_the_file_then_the_default() -> None:
    config = VibeyConfig(
        project=ProjectConfig(name="demo"),
        queue=QueueConfig(backend="rabbitmq"),
        bus=BusConfig(amqp_url="amqp://file/", prefix="p", vhost="v"),
    )

    assert QueueBackendResolver().resolve(None, {}) == QueueBackendSettings()
    declared = QueueBackendResolver().resolve(config, {"VIBEY_QUEUE_BACKEND": ""})
    assert (declared.backend, declared.amqp_url, declared.prefix) == (
        "rabbitmq",
        "amqp://file/",
        "p",
    )
    overridden = QueueBackendResolver().resolve(
        config,
        {
            "VIBEY_QUEUE_BACKEND": "postgres",
            "VIBEY_BUS_AMQP_URL": "amqp://env/",
            "VIBEY_BUS_VHOST": "w",
            "VIBEY_BUS_PREFIX": "q",
        },
    )
    assert (overridden.backend, overridden.amqp_url, overridden.vhost, overridden.prefix) == (
        "postgres",
        "amqp://env/",
        "w",
        "q",
    )
    with pytest.raises(ConfigError):
        QueueBackendResolver().resolve(None, {"VIBEY_QUEUE_BACKEND": "sqlite"})


def test_the_declared_vhost_fills_a_url_that_names_none() -> None:
    named = QueueBackendSettings(amqp_url="amqp://h/own", vhost="v")
    bare = QueueBackendSettings(amqp_url="amqp://h:5672/", vhost="v")

    assert QueueBackendResolver().connection_url(named) == "amqp://h/own"
    assert QueueBackendResolver().connection_url(bare) == "amqp://h:5672/v"


def test_no_url_is_refused_with_both_remedies() -> None:
    with pytest.raises(QueueBackendNotConfigured) as refused:
        RabbitMqQueueComposition(QueueBackendSettings(backend="rabbitmq"), clock=_Clock())

    assert "export VIBEY_BUS_AMQP_URL=amqp://USER:PASS@HOST:5672/" in str(refused.value)
    assert "export VIBEY_QUEUE_BACKEND=postgres" in str(refused.value)


async def test_the_composed_queue_serves_the_broker_and_connects_lazily() -> None:
    broker = InMemoryAmqpClient()
    composition = RabbitMqQueueComposition(
        QueueBackendSettings(backend="rabbitmq", amqp_url="amqp://h/"),
        clock=_Clock(),
        client_factory=lambda settings: broker,
    )
    store = InMemoryResourcesFactory.wired()

    queue = composition.compose(store, None)  # type: ignore[arg-type]
    queue.consumer.set_prefetch(3)

    assert isinstance(queue.jobs, RabbitMqJobRepository)
    # Both writers -- the records' and the gates' -- ledger what they dispatch (#625).
    assert isinstance(queue.jobs._records._writer, LedgeredDispatchOutboxWriter)
    assert queue.gates._dispatch_writer is queue.jobs._records._writer
    assert isinstance(queue.wakeup, RabbitMqJobWakeupOpener)
    notifier = await queue.wakeup.open()
    await queue.wakeup.close(notifier)
    assert await queue.consumer.drain() == 0
    assert broker.published == []


async def test_the_database_queue_has_nothing_to_drain() -> None:
    control = PostgresQueueConsumerControl()
    control.set_prefetch(2)

    assert await control.drain() == 0


async def test_build_app_composes_the_backend_the_config_names() -> None:
    project = ProjectConfig(name="demo")
    # The job queue is what is under test, so the surfaces stay in-process and need no broker.
    surfaces = SurfacesConfig(transport="direct")
    rabbit = VibeyConfig(
        project=project,
        surfaces=surfaces,
        queue=QueueConfig(backend="rabbitmq"),
        bus=BusConfig(amqp_url="amqp://h/"),
    )

    async with InMemoryApp(
        config=VibeyConfig(project=project, surfaces=surfaces)
    ).open_app() as plain:
        assert isinstance(plain.queue_consumer, PostgresQueueConsumerControl)
    async with InMemoryApp(config=rabbit).open_app() as composed:
        assert isinstance(composed.jobs, RabbitMqJobRepository)
        assert isinstance(composed.queue_consumer, RabbitMqQueueConsumerControl)
        # What the broker holds is sampled too (8.g, #662).
        assert any(
            isinstance(source, RabbitMqQueueSampler) for source in composed.measurement_sources
        )
