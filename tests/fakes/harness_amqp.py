# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The harness topology over the in-memory broker (ADR-0045 amendment A2: the fake for a class
that only composes over a store)."""

from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.engine.services.test_harness_names import TestHarnessNames
from vibey.infrastructure.engine.services.test_harness_settings import TestHarnessSettings
from vibey.infrastructure.engine.services.test_harness_topology import TestHarnessTopology


class InMemoryHarnessTopology(TestHarnessTopology):
    def __init__(self) -> None:
        super().__init__(
            client=InMemoryAmqpClient(),
            names=TestHarnessNames(prefix="vibey", instance="memory"),
            settings=TestHarnessSettings.from_sources(None, {"HOME": "/memory"}, hostname="memory"),
        )
