# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
    AmqpClientInterface,
)
from vibey.infrastructure.engine.services.interfaces.test_harness_names_interface import (
    TestHarnessNamesInterface,
)
from vibey.infrastructure.engine.services.interfaces.test_harness_settings_interface import (
    TestHarnessSettingsInterface,
)
from vibey.infrastructure.engine.services.interfaces.test_harness_topology_interface import (
    TestHarnessTopologyInterface,
)


class TestHarnessTopology(TestHarnessTopologyInterface):
    """Declared in code at start (12.c): one quorum queue per machine with a single active
    consumer (a restart, never a second copy, 8.c), a delivery limit and a dead-letter exchange
    (never retried forever, never silently dropped, 8.e), and a consumer timeout longer than
    the longest run."""

    __test__ = False

    def __init__(
        self,
        *,
        client: AmqpClientInterface,
        names: TestHarnessNamesInterface,
        settings: TestHarnessSettingsInterface,
    ) -> None:
        self._client = client
        self._names = names
        self._settings = settings
        self._declared = False

    def request_queue_arguments(self) -> dict[str, object]:
        return {
            "x-queue-type": "quorum",
            "x-single-active-consumer": True,
            "x-delivery-limit": self._settings.delivery_limit,
            "x-dead-letter-exchange": self._names.dead_exchange(),
            "x-dead-letter-strategy": "at-least-once",
            "x-overflow": "reject-publish",
            "x-consumer-timeout": (self._settings.run_bound_seconds + 600) * 1000,
        }

    async def declare(self) -> None:
        """Declare everything once; a later call on this object declares nothing."""
        if self._declared:
            return
        names = self._names
        await self._client.declare_exchange(names.exchange(), "direct")
        await self._client.declare_exchange(names.dead_exchange(), "direct")
        await self._client.declare_queue(
            names.request_queue(), arguments=self.request_queue_arguments()
        )
        await self._client.bind(names.request_queue(), names.exchange(), names.routing_key())
        await self._client.declare_queue(names.dead_queue(), arguments={"x-queue-type": "quorum"})
        await self._client.bind(names.dead_queue(), names.dead_exchange(), names.routing_key())
        self._declared = True
