# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.engine.models.vibey_error import VibeyError


class DatabaseNotConfigured(VibeyError):
    """VIBEY_PG_URL is unset and there is no safe default to invent."""

    def __init__(self) -> None:
        super().__init__(
            "VIBEY_PG_URL is not set. vibey will not guess a database.\n"
            "  export VIBEY_PG_URL=postgresql://user@localhost:5432/vibey"
        )
