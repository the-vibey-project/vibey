# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.engine.models.vibey_error import VibeyError
from vibey.infrastructure.engine.services.postgres import Postgres


class UnsupportedPostgresVersion(VibeyError):
    """The configured database is below vibey's PostgreSQL compatibility floor."""

    def __init__(self, value: object) -> None:
        self.value = value
        super().__init__(
            f"PostgreSQL server version {value!r} is not supported; "
            f"vibey requires PostgreSQL {Postgres.POSTGRES_MIN_MAJOR}+"
        )
