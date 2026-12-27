# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING
from urllib.parse import quote, urlsplit, urlunsplit

from vibey.bootstrap.engine.services.interfaces.loop_client_composition_interface import (
    LoopClientCompositionInterface,
)
from vibey.domain.engine.services.run_protocol_codec import RunProtocolCodec
from vibey.domain.engine.services.run_queue_names import RunQueueNames
from vibey.infrastructure.bootstrap.models.amqp_settings import AmqpSettings
from vibey.infrastructure.bootstrap.services.amqp_client import AmqpClient
from vibey.infrastructure.engine.services.loop_client import LoopClient
from vibey.infrastructure.engine.services.loop_readiness import LoopReadiness

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
    from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
        AmqpClientInterface,
    )
    from vibey.infrastructure.engine.models.engine_invocation_settings import (
        EngineInvocationSettings,
    )
    from vibey.infrastructure.engine.services.interfaces.loop_client_interface import (
        LoopClientInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.loop_readiness_interface import (
        LoopReadinessInterface,
    )


class LoopClientComposition(LoopClientCompositionInterface):
    """The loop bus has its own connection: the job queue's has another lifecycle."""

    CONNECTION_NAME = "vibey.loop.client"

    def __init__(
        self,
        *,
        settings: EngineInvocationSettings,
        clock: ClockInterface,
        amqp_factory: Callable[[AmqpSettings], AmqpClientInterface] = AmqpClient,
    ) -> None:
        self._settings = settings
        self._clock = clock
        self._amqp_factory = amqp_factory
        self._amqp: AmqpClientInterface | None = None
        self._client: LoopClient | None = None

    async def open(self) -> LoopClientInterface:
        if self._client is None:
            self._amqp = self._amqp_factory(
                AmqpSettings(self.broker_url(self._settings), connection_name=self.CONNECTION_NAME)
            )
            client = LoopClient(
                amqp=self._amqp,
                names=RunQueueNames(prefix=self._settings.prefix),
                codec=RunProtocolCodec(),
                clock=self._clock,
            )
            await client.start()
            self._client = client
        return self._client

    async def readiness(self) -> LoopReadinessInterface:
        await self.open()
        assert self._amqp is not None  # nosec B101 - open() built it
        return LoopReadiness(amqp=self._amqp, names=RunQueueNames(prefix=self._settings.prefix))

    @staticmethod
    def broker_url(settings: EngineInvocationSettings) -> str:
        """The URL with the declared vhost, when the URL names none itself."""
        url, vhost = settings.amqp_url or "", settings.vhost
        parts = urlsplit(url)
        if parts.path.strip("/") or vhost == "/":
            return url
        return urlunsplit(parts._replace(path="/" + quote(vhost, safe="")))

    async def aclose(self) -> None:
        client, self._client = self._client, None
        amqp, self._amqp = self._amqp, None
        try:
            if client is not None:
                await client.stop()
        finally:
            if amqp is not None:
                await amqp.close()
