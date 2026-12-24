# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `OrmTables` offers: the signatures of its public methods; interfaces declare, they never consume."""

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class OrmTablesInterface(Protocol):
    def table(self, name: str) -> Any:
        """The mapped SQLAlchemy `Table` of that relation; `KeyError` for any other name."""
        ...
