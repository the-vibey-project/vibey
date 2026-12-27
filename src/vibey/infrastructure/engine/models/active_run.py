# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from datetime import datetime

from vibey.domain.engine.contracts.run_request import RunRequest
from vibey.infrastructure.bootstrap.services.interfaces.amqp_delivery_interface import (
    AmqpDeliveryInterface,
)
from vibey.infrastructure.engine.services.interfaces.local_run_interface import LocalRunInterface


@dataclass(slots=True)
class ActiveRun:
    """One request a seat host is running. `delivery` is the one to settle when the run
    ends: a redelivery of the same request replaces it."""

    request: RunRequest
    delivery: AmqpDeliveryInterface
    started_at: datetime
    run: LocalRunInterface | None = None
    abandoned: bool = False
