# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.domain.engine.models.vibey_error import VibeyError


class PostgresAdminUnavailable(VibeyError):
    """There is no `psql`, or no way to run it as the administrator."""
