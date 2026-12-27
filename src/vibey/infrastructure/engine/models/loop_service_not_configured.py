# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.engine.models.vibey_error import VibeyError


class LoopServiceNotConfigured(VibeyError):
    """A loop service is the loop bus's own consumer: without an AMQP URL there is nothing
    for it to serve. Raised before any broker use."""

    def __init__(self) -> None:
        super().__init__(
            "vibey loop-service needs the loop bus, but no AMQP URL is configured:\n"
            "  export VIBEY_BUS_AMQP_URL=amqp://USER:PASS@HOST:5672/"
        )
