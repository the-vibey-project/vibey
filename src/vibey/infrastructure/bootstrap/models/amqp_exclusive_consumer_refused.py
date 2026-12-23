# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A second exclusive consumer was refused."""

from __future__ import annotations

from vibey.infrastructure.bootstrap.models.amqp_error import AmqpError


class AmqpExclusiveConsumerRefused(AmqpError):
    """A consumer was refused because of exclusivity: sub-doctrine 8.c's single instance."""

    def __init__(self, queue: str) -> None:
        super().__init__(
            f"queue {queue!r} refused the consumer: it is, or would be, consumed exclusively"
        )
        self.queue = queue
