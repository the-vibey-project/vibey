# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `AsyncEngineFactory` offers: the signatures of its public methods; interfaces declare, they never consume."""

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class AsyncEngineFactoryInterface(Protocol):
    def url(self, dsn: str) -> str:
        """The DSN with the asyncpg driver named, when it is a plain PostgreSQL one, and
        `sslmode` spelled as that driver's dialect takes it."""
        ...

    def create(self, dsn: str, **options: Any) -> Any:
        """Build an `AsyncEngine` for the DSN. Nothing connects yet."""
        ...

    def from_env(self, *, dsn_env: str = ..., **options: Any) -> Any:
        """`create`, with the DSN read from a required environment variable."""
        ...
