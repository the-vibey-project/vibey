# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.engine.models.vibey_error import VibeyError


class MigrationChecksumError(VibeyError):
    def __init__(self, version: str) -> None:
        self.version = version
        super().__init__(
            f"migration {version!r} has changed since it was applied "
            "-- edited migrations are not allowed"
        )
