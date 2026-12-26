# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.engine.models.vibey_error import VibeyError


class AppendOnlyViolation(VibeyError):
    """A statement through the ORM seam tried to update or delete an append-only table."""

    def __init__(self, table: str) -> None:
        self.table = table
        super().__init__(
            f"{table!r} is append-only: vibey never updates or deletes a ledger row "
            "(corrections are new events)"
        )
