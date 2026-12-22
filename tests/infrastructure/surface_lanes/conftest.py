# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Fixtures for the surface lanes. What needs a real service is marked `integration`."""

import os
from collections.abc import Iterable
from pathlib import Path

import pytest

from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient


class ServiceBackedMarker:
    """Marks `integration` on each item under `root` that asks for a fixture a service backs."""

    FIXTURES = frozenset({"amqp_url", "cache_url", "migrated_pool", "database_url"})

    def __init__(self, root: Path) -> None:
        self._root = root

    def apply(self, items: Iterable[pytest.Item]) -> None:
        for item in items:
            asked = getattr(item, "fixturenames", ())
            if item.path.is_relative_to(self._root) and self.FIXTURES.intersection(asked):
                item.add_marker(pytest.mark.integration)


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    ServiceBackedMarker(Path(__file__).parent).apply(items)


@pytest.fixture
def memory_amqp() -> InMemoryAmqpClient:
    return InMemoryAmqpClient()


@pytest.fixture
def amqp_url() -> str:
    url = os.environ.get("VIBEY_TEST_AMQP_URL")
    if not url:
        pytest.skip("VIBEY_TEST_AMQP_URL is not set")
    return url


@pytest.fixture
def cache_url() -> str:
    url = os.environ.get("VIBEY_TEST_CACHE_URL")
    if not url:
        pytest.skip("VIBEY_TEST_CACHE_URL is not set")
    return url
