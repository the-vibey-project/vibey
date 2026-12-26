# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Sends what an `AsyncOutbox` holds, one claimed batch at a time."""

import logging
from collections.abc import Awaitable, Callable

from vibey.infrastructure.bootstrap.contracts.outbox_message import OutboxMessage
from vibey.infrastructure.bootstrap.repositories.interfaces.async_outbox_interface import (
    AsyncOutboxInterface,
)
from vibey.infrastructure.bootstrap.services.interfaces.async_outbox_drainer_interface import (
    AsyncOutboxDrainerInterface,
)


class AsyncOutboxDrainer(AsyncOutboxDrainerInterface):
    """A sender that raises costs its message one attempt; the rest of the batch still goes.

    Hand it an outbox on a connection in autocommit isolation (for a `PostgresOrm`,
    `orm.autocommit()`), so no transaction stays open while the sender runs.
    """

    _logger = logging.getLogger(__name__)

    def __init__(
        self,
        outbox: AsyncOutboxInterface,
        sender: Callable[[OutboxMessage], Awaitable[None]],
    ) -> None:
        self._outbox = outbox
        self._sender = sender

    async def drain(self, limit: int, *, max_attempts: int = 5) -> int:
        sent = 0
        for message in await self._outbox.claim_batch(limit, max_attempts=max_attempts):
            try:
                await self._sender(message)
            except Exception as exc:
                await self._outbox.mark_failed(message.id, str(exc), max_attempts=max_attempts)
                self._logger.warning("outbox drain failed for %s: %s", message.id, exc)
            else:
                await self._outbox.mark_sent(message.id)
                sent += 1
        return sent
