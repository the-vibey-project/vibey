# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PostgresReadiness:
    """Whether a supported local PostgreSQL accepts connections, why not, and which package
    manager (`brew`, `pacman`, `apt-get` or `dnf`) would install it; None when the host has none."""

    ready: bool
    detail: str
    package_manager: str | None
