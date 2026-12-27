# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A server DSN pointed at one of its databases."""

from urllib.parse import urlsplit


class ServerDsn:
    """Rewrites the database of a DSN and keeps everything else.

    Not a split on the last ``/``: the embedded server's DSN names its Unix socket directory
    in a query string (``?host=/path``, #467), which such a split would cut in two.
    """

    @staticmethod
    def with_database(dsn: str, database: str) -> str:
        parts = urlsplit(dsn)
        query = f"?{parts.query}" if parts.query else ""
        return f"{parts.scheme}://{parts.netloc}/{database}{query}"
