# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.engine.models.vibey_error import VibeyError


class MigrationLockTimeout(VibeyError):
    """Another process held the migration lock for longer than this one would wait."""

    def __init__(self, key: int, timeout_seconds: float, holders: tuple[int, ...]) -> None:
        from vibey.infrastructure.engine.repositories.postgres_migrator import PostgresMigrator

        self.key = key
        self.timeout_seconds = timeout_seconds
        self.holders = holders
        held_by = ", ".join(str(pid) for pid in holders) or "none (released as this wait gave up)"
        super().__init__(
            f"gave up after {timeout_seconds:g}s waiting for the migration lock "
            f"(advisory key {key}); held by backend pid(s): {held_by}. "
            "Look the holder up by pid in pg_stat_activity, "
            f"or wait longer by raising {PostgresMigrator.LOCK_TIMEOUT_ENV}."
        )
