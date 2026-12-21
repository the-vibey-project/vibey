# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One declared queue of the in-memory broker."""

from __future__ import annotations

from collections import deque
from collections.abc import Mapping
from dataclasses import dataclass, field

from vibey.infrastructure.bootstrap.models._stored_amqp_message import _StoredAmqpMessage


@dataclass
class _AmqpQueueState:
    arguments: Mapping[str, object]
    durable: bool
    exclusive: bool
    auto_delete: bool
    messages: deque[_StoredAmqpMessage] = field(default_factory=deque)
    pushing: bool = False
