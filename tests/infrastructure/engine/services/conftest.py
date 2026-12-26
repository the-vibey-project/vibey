# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import os

import pytest

from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient


@pytest.fixture
def memory_amqp() -> InMemoryAmqpClient:
    return InMemoryAmqpClient()


@pytest.fixture
def amqp_url() -> str:
    url = os.environ.get("VIBEY_TEST_AMQP_URL")
    if not url:
        pytest.skip("VIBEY_TEST_AMQP_URL is not set")
    return url
