# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.vibey_error import VibeyError


class SurfaceTransportNotConfigured(VibeyError):
    """`[surfaces] transport` is `queue`, the default, but no AMQP URL is configured
    (ADR-0047 section 2). Names both remedies, as `DatabaseNotConfigured` does."""

    def __init__(self) -> None:
        super().__init__(
            '[surfaces] transport is "queue" (the default) but no AMQP URL is configured. '
            "Either\n"
            "  export VIBEY_BUS_AMQP_URL=amqp://USER:PASS@HOST:5672/\n"
            "(`vibey install --rabbitmq` installs a broker; `vibey surface serve --all` runs "
            "the lanes)\n"
            "or keep every surface in-process (sub-doctrine 8.f is then not held):\n"
            "  export VIBEY_SURFACES_TRANSPORT=direct"
        )
