# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.domain.engine.models.state_sync_refused import StateSyncRefused


class SchemaMismatch(StateSyncRefused):
    """The two ends have applied different migrations: migrate first, then sync."""
