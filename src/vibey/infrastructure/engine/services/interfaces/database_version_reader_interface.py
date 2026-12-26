# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract of reading a database server's version. Interfaces declare; they never
consume."""

from typing import Protocol, runtime_checkable


@runtime_checkable
class DatabaseVersionReaderInterface(Protocol):
    async def version(self, dsn: str) -> str:
        """The version of the server `dsn` reaches."""
        ...
