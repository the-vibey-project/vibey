# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class FilesConfig:
    """`[files]`: the File storage surface (sovereign default: Nextcloud)."""

    url: str | None = None
    user: str | None = None
    password: str | None = None
