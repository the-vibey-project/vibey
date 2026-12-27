# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.engine.models.vibey_error import VibeyError


class SchemaNotMigrated(VibeyError):
    """The application role may not migrate, and migrations are pending."""

    def __init__(self, pending: tuple[str, ...]) -> None:
        self.pending = pending
        super().__init__(
            f"{len(pending)} migration(s) pending ({', '.join(pending)}) and VIBEY_PG_URL's "
            "role may not apply them: run `VIBEY_PG_MIGRATE_URL=<the owner's DSN> vibey "
            "migrate` (never exported: only that command may hold the owner's DSN)"
        )
