# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class PublishKind(StrEnum):
    """What publishing does for this project."""

    PULL_REQUEST = "pull_request"
    NEW_REPOSITORY = "new_repository"
