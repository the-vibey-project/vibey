# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""What `OrmDatabaseVersionReader` offers: the version port. Interfaces declare; they never
consume."""

from typing import Protocol, runtime_checkable

from vibey.infrastructure.engine.services.interfaces.database_version_reader_interface import (
    DatabaseVersionReaderInterface,
)


@runtime_checkable
class OrmDatabaseVersionReaderInterface(DatabaseVersionReaderInterface, Protocol):
    """The version port, read through the family's ORM."""
