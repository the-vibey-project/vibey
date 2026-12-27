# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The RabbitMQ queue was selected without a broker to reach."""

from vibey.domain.engine.models.vibey_error import VibeyError


class QueueBackendNotConfigured(VibeyError):
    def __init__(self) -> None:
        super().__init__(
            "the rabbitmq queue backend needs a broker. Either set its URL:\n"
            "  export VIBEY_BUS_AMQP_URL=amqp://USER:PASS@HOST:5672/\n"
            "or use the database queue:\n"
            "  export VIBEY_QUEUE_BACKEND=postgres"
        )
