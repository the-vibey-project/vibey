# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The production engine factory; SQLAlchemy is imported on use."""

from __future__ import annotations

from typing import Any

from vibey.infrastructure.bootstrap.repositories.interfaces.sql_engine_factory_interface import (
    SqlEngineFactoryInterface,
)


class SqlEngineFactory(SqlEngineFactoryInterface):
    def create(self, dsn: str, **kwargs: Any) -> Any:
        from sqlalchemy import create_engine  # type: ignore[import-untyped]

        return create_engine(dsn, **kwargs)
