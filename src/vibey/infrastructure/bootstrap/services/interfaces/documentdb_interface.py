# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Documentdb` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class DocumentdbInterface(Protocol):
    @staticmethod
    def mongo_client_from_env(*, uri_env: str = ...) -> Any:
        """Build a pymongo ``MongoClient`` from env."""
        ...

    @staticmethod
    def documentdb_health(*, uri_env: str = ..., database_env: str = ...) -> dict[str, Any]:
        """Return ``{status, latency_ms}`` for health probes."""
        ...
