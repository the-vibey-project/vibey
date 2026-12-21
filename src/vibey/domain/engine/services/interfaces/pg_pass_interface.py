# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.pg_pass_entry import PgPassEntry


@runtime_checkable
class PgPassInterface(Protocol):
    def entries(self, text: str) -> tuple[PgPassEntry, ...]:
        """Every well-formed line of a password file, in order."""
        ...

    def password_for(self, text: str, host: str, port: int, database: str, user: str) -> str | None:
        """The password libpq would use for that connection, or None."""
        ...

    def with_entry(self, text: str, entry: PgPassEntry) -> str:
        """The file's text with one more line at its end."""
        ...
