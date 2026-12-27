# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The parts of one composed RabbitMQ queue that an app is built over."""

from dataclasses import dataclass

from vibey.application.engine.services.interfaces.human_gate_repository_interface import (
    HumanGateRepositoryInterface,
)
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.queue_consumer_control_interface import (
    QueueConsumerControlInterface,
)
from vibey.bootstrap.engine.services.interfaces.job_wakeup_opener_interface import (
    JobWakeupOpenerInterface,
)
from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
    AmqpClientInterface,
)


@dataclass(frozen=True, slots=True)
class RabbitMqQueue:
    jobs: JobRepositoryInterface
    gates: HumanGateRepositoryInterface
    wakeup: JobWakeupOpenerInterface
    consumer: QueueConsumerControlInterface
    client: AmqpClientInterface
