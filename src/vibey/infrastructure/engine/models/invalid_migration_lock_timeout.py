# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.engine.models.vibey_error import VibeyError


class InvalidMigrationLockTimeout(VibeyError):
    """The configured wait is not a number of seconds Postgres can honour."""

    def __init__(self, value: str) -> None:
        from vibey.infrastructure.engine.repositories.postgres_migrator import PostgresMigrator

        self.value = value
        super().__init__(
            f"migration lock timeout {value!r} is not a number of seconds from 0 "
            f"(wait indefinitely) to {PostgresMigrator.MAX_LOCK_TIMEOUT_MS / 1000:g}; "
            f"set {PostgresMigrator.LOCK_TIMEOUT_ENV} to one, or unset it for the "
            f"{PostgresMigrator.DEFAULT_LOCK_TIMEOUT_SECONDS:g}s default"
        )
