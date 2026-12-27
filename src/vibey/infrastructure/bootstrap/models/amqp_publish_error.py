# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A message was not accepted by the broker."""

from __future__ import annotations

from vibey.infrastructure.bootstrap.models.amqp_error import AmqpError


class AmqpPublishError(AmqpError):
    """A message was not accepted by the broker."""
