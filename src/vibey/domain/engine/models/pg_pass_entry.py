# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PgPassEntry:
    """One password-file line. `*` in any of the first four fields matches anything."""

    host: str
    port: int | str
    database: str
    user: str
    password: str
