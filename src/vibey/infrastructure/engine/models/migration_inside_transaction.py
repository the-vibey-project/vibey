# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.engine.models.vibey_error import VibeyError


class MigrationInsideTransaction(VibeyError):
    """apply() was handed a connection with a transaction already open."""

    def __init__(self) -> None:
        super().__init__(
            "migrations must run on a connection with no open transaction: each one "
            "commits on its own while the migration lock is held, and inside an outer "
            "transaction nothing would commit until after the lock was released"
        )
