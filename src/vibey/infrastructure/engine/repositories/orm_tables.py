# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The mapped relations as typed SQLAlchemy `Table`s, for writing Core statements."""

from sqlalchemy import MetaData, Table
from sqlmodel import SQLModel

from vibey.infrastructure.engine.repositories.interfaces.orm_tables_interface import (
    OrmTablesInterface,
)
from vibey.infrastructure.engine.repositories.orm_models import OrmModels


class OrmTables(OrmTablesInterface):
    """Holds no state of its own, so a repository builds one wherever it needs one."""

    def __init__(
        self, metadata: MetaData = SQLModel.metadata, names: frozenset[str] | None = None
    ) -> None:
        self._metadata = metadata
        # Asking for the names imports every model, which is what registers its table.
        self._names = OrmModels.orm_table_names() if names is None else names

    def table(self, name: str) -> Table:
        if name not in self._names:
            raise KeyError(
                f"no mapped relation {name!r}: add its model to OrmModels.orm_table_models()"
            )
        return self._metadata.tables[name]
