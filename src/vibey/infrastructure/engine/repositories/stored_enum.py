# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A PostgreSQL enum column that reads any label the database holds."""

from typing import Any

from sqlalchemy.dialects.postgresql import ENUM
from sqlalchemy.types import TypeDecorator

from vibey.infrastructure.engine.repositories.interfaces.stored_enum_interface import (
    StoredEnumInterface,
)


class StoredEnum(TypeDecorator[str], StoredEnumInterface):
    """`postgresql.ENUM` for the database, a plain string for Python.

    SQLAlchemy's enum type raises `LookupError` on a label it was not declared with, which
    a newer vibey may have added (vibey#287); the row mappers decide what an unknown label
    means, so the column hands them the text. Binding and casts stay the enum's own.
    """

    impl = ENUM
    cache_ok = True

    def result_processor(self, dialect: Any, coltype: Any) -> Any:
        return None
