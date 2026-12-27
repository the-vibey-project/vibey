# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The one database seam refuses a URL that is not PostgreSQL."""

from vibey.domain.engine.models.vibey_error import VibeyError


class UnsupportedDatabaseUrl(VibeyError):
    """Names the scheme and nothing else of the URL: the rest can carry a password."""

    def __init__(self, dsn: str) -> None:
        scheme, separator, _ = dsn.partition("://")
        # Without "://" the whole string would be the "scheme", and may be a
        # keyword DSN holding a password.
        self.scheme = scheme if separator else ""
        super().__init__(
            f"unsupported database URL scheme {self.scheme!r} "
            "-- vibey runs on PostgreSQL only (ADR-0002)"
        )
