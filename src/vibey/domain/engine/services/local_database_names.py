# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.invalid_database_name import InvalidDatabaseName
from vibey.domain.engine.models.local_database import LocalDatabase
from vibey.domain.engine.services.interfaces.local_database_names_interface import (
    LocalDatabaseNamesInterface,
)


@dataclass(frozen=True, slots=True)
class LocalDatabaseNames(LocalDatabaseNamesInterface):
    """The database, its two roles, and where the server listens."""

    database: str
    owner_role: str
    app_role: str
    host: str
    port: int

    def __post_init__(self) -> None:
        for label, value in (
            ("database", self.database),
            ("owner role", self.owner_role),
            ("application role", self.app_role),
        ):
            if LocalDatabase._IDENTIFIER.fullmatch(value) is None:
                raise InvalidDatabaseName(
                    f"the {label} name {value!r} is not a plain lowercase identifier: use "
                    "letters a-z, digits and _, starting with a letter or _, at most 63"
                )
        if self.owner_role == self.app_role:
            raise InvalidDatabaseName(
                "the owner role and the application role must differ: the application role "
                "may not own the schema (ADR-0055)"
            )
        if not self.host or any(ch in LocalDatabase._HOST_BREAKERS for ch in self.host):
            raise InvalidDatabaseName(f"the host {self.host!r} cannot be put in a DSN")
        if not 0 < self.port <= LocalDatabase._MAX_PORT:
            raise InvalidDatabaseName(
                f"the port {self.port} is not a TCP port (1-{LocalDatabase._MAX_PORT})"
            )

    @property
    def roles(self) -> tuple[str, str]:
        """The owner, then the application role."""
        return (self.owner_role, self.app_role)

    def dsn(self, role: str) -> str:
        """The DSN `role` connects with. No password: libpq and asyncpg find it in the file."""
        return f"postgresql://{role}@{self.host}:{self.port}/{self.database}"

    @property
    def owner_dsn(self) -> str:
        """For `vibey migrate` alone (`VIBEY_PG_MIGRATE_URL`), never exported."""
        return self.dsn(self.owner_role)

    @property
    def app_dsn(self) -> str:
        """What every other vibey command connects with (`VIBEY_PG_URL`)."""
        return self.dsn(self.app_role)
