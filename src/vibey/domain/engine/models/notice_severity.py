# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class NoticeSeverity(StrEnum):
    """The severity hint on a `notice` update (the client's `session.notices` capability)."""

    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
