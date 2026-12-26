# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Builds the database engine `SqlHandler` inserts through."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class SqlEngineFactoryInterface(Protocol):
    def create(self, dsn: str, **kwargs: Any) -> Any:
        """An engine with `dialect.name`, `begin` and `dispose`. An `ImportError` means
        SQLAlchemy is absent."""
        ...
