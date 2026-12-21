# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.infrastructure.bootstrap.models.unrecoverable_error import UnrecoverableError


class UpstreamResourceMissing(UnrecoverableError):
    """A resource expected to exist (blob, table row, secret) was 404."""
