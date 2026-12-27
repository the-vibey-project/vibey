# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What one surface lane measures."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.contracts.surface_request import SurfaceRequest
    from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
        AmqpClientInterface,
    )
    from vibey.infrastructure.engine.models.operation_outcome import OperationOutcome
    from vibey.infrastructure.engine.services.interfaces.cache_lane_handler_interface import (
        CacheLaneHandlerInterface,
    )


@runtime_checkable
class SurfaceLaneMeterInterface(Protocol):
    def observe(self, request: SurfaceRequest, outcome: OperationOutcome) -> None:
        """Log one operation, without its values, and count it in this interval."""
        ...

    def observe_malformed(self) -> None:
        """Count a delivery the lane could not take as a request."""
        ...

    async def flush(
        self,
        client: AmqpClientInterface,
        queues: Mapping[str, str],
        cache: CacheLaneHandlerInterface | None = None,
    ) -> Mapping[str, object]:
        """Log the interval's measurements with each queue's state, then start the next."""
        ...

    def take_read_latencies(self) -> tuple[float, ...]:
        """The read service times, in seconds, seen since the last call."""
        ...
