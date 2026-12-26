# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The RabbitMQ topology of one machine's test queue (#737, 8.e)."""

from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.engine.services import test_harness_names as names_module
from vibey.infrastructure.engine.services import test_harness_settings as settings_module
from vibey.infrastructure.engine.services import test_harness_topology as topology_module
from vibey.infrastructure.engine.services.interfaces import (
    test_harness_names_interface as names_interface,
)
from vibey.infrastructure.engine.services.interfaces import (
    test_harness_topology_interface as topology_interface,
)


class DeclarationCounting(InMemoryAmqpClient):
    """The family's broker, counting what it is asked to declare."""

    def __init__(self) -> None:
        super().__init__()
        self.calls: list[tuple[object, ...]] = []

    async def declare_exchange(self, name: str, kind: str) -> None:
        self.calls.append(("exchange", name, kind))
        await super().declare_exchange(name, kind)

    async def declare_queue(
        self,
        name: str,
        *,
        arguments: object = None,
        durable: bool = True,
        exclusive: bool = False,
        auto_delete: bool = False,
    ) -> str:
        self.calls.append(("queue", name, arguments))
        return await super().declare_queue(
            name,
            arguments=arguments,  # type: ignore[arg-type]
            durable=durable,
            exclusive=exclusive,
            auto_delete=auto_delete,
        )

    async def bind(self, queue: str, exchange: str, routing_key: str) -> None:
        self.calls.append(("bind", queue, exchange, routing_key))
        await super().bind(queue, exchange, routing_key)


def _names() -> names_module.TestHarnessNames:
    return names_module.TestHarnessNames(prefix="vibey", instance="mac-1")


def _settings() -> settings_module.TestHarnessSettings:
    return settings_module.TestHarnessSettings.from_sources(None, {"HOME": "/h"}, hostname="t")


def _topology(client: InMemoryAmqpClient) -> topology_module.TestHarnessTopology:
    return topology_module.TestHarnessTopology(client=client, names=_names(), settings=_settings())


def test_names() -> None:
    names = _names()
    assert names.exchange() == "vibey.tests"
    assert names.request_queue() == "vibey.tests.mac-1"
    assert names.routing_key() == "mac-1"
    assert names.dead_exchange() == "vibey.tests.dlx"
    assert names.dead_queue() == "vibey.tests.mac-1.dead"


def test_request_queue_arguments_are_exact() -> None:
    settings = _settings()
    assert _topology(InMemoryAmqpClient()).request_queue_arguments() == {
        "x-queue-type": "quorum",
        "x-single-active-consumer": True,
        "x-delivery-limit": settings.delivery_limit,
        "x-dead-letter-exchange": "vibey.tests.dlx",
        "x-dead-letter-strategy": "at-least-once",
        "x-overflow": "reject-publish",
        "x-consumer-timeout": (settings.run_bound_seconds + 600) * 1000,
    }


async def test_declare_is_idempotent() -> None:
    client = DeclarationCounting()
    topology = _topology(client)
    await topology.declare()
    await topology.declare()
    assert client.calls == [
        ("exchange", "vibey.tests", "direct"),
        ("exchange", "vibey.tests.dlx", "direct"),
        ("queue", "vibey.tests.mac-1", topology.request_queue_arguments()),
        ("bind", "vibey.tests.mac-1", "vibey.tests", "mac-1"),
        ("queue", "vibey.tests.mac-1.dead", {"x-queue-type": "quorum"}),
        ("bind", "vibey.tests.mac-1.dead", "vibey.tests.dlx", "mac-1"),
    ]


async def test_routing_and_dead_lettering(memory_amqp: InMemoryAmqpClient) -> None:
    await _topology(memory_amqp).declare()
    await memory_amqp.publish("vibey.tests", "mac-1", b"{}", AmqpProperties())
    delivery = await memory_amqp.get("vibey.tests.mac-1")
    assert delivery is not None
    assert await delivery.dead_letter()
    dead = await memory_amqp.get("vibey.tests.mac-1.dead")
    assert dead is not None
    assert (dead.body, dead.routing_key) == (b"{}", "mac-1")


def test_classes_satisfy_their_interfaces() -> None:
    assert isinstance(_names(), names_interface.TestHarnessNamesInterface)
    assert isinstance(
        _topology(InMemoryAmqpClient()), topology_interface.TestHarnessTopologyInterface
    )
