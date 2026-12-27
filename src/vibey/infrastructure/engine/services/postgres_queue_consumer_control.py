# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The database queue has no consumer to size or drain."""

from vibey.infrastructure.engine.services.interfaces.postgres_queue_consumer_control_interface import (
    PostgresQueueConsumerControlInterface,
)


class PostgresQueueConsumerControl(PostgresQueueConsumerControlInterface):
    def set_prefetch(self, n: int) -> None:
        del n

    async def drain(self) -> int:
        return 0
