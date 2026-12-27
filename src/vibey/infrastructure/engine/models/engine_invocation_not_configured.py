# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.engine.models.vibey_error import VibeyError


class EngineInvocationNotConfigured(VibeyError):
    """Something needs the loop bus and no AMQP URL is configured. Raised before any
    database or broker use, and it names both ways out."""

    def __init__(self) -> None:
        super().__init__(
            "engines.invocation is service, but no AMQP URL is configured. Either:\n"
            "  export VIBEY_BUS_AMQP_URL=amqp://USER:PASS@HOST:5672/\n"
            "or keep engines as local processes:\n"
            "  export VIBEY_ENGINE_INVOCATION=subprocess"
        )
