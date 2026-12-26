# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The server version a DSN reaches, read through the family's one database seam (issue #456,
ADR-0017)."""

from collections.abc import Callable

from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.postgres_orm import PostgresOrm
from vibey.infrastructure.engine.services.interfaces.orm_database_version_reader_interface import (
    OrmDatabaseVersionReaderInterface,
)


class OrmDatabaseVersionReader(OrmDatabaseVersionReaderInterface):
    """No statement of its own: the version is what the dialect learned when it connected."""

    def __init__(self, *, orm_factory: Callable[[str], PostgresOrmInterface] | None = None) -> None:
        self._orm_factory = orm_factory or PostgresOrm.from_dsn

    async def version(self, dsn: str) -> str:
        orm = self._orm_factory(dsn)
        try:
            async with orm.connect() as connection:
                info = connection.dialect.server_version_info
        finally:
            await orm.dispose()
        return "unknown" if not info else ".".join(str(part) for part in info)
