# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The client was used after it was closed."""

from __future__ import annotations

from vibey.infrastructure.bootstrap.models.amqp_error import AmqpError


class AmqpNotConnected(AmqpError):
    """The client was used after it was closed."""
