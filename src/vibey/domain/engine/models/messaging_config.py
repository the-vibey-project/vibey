# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class MessagingConfig:
    """`[messaging]`: the Messaging surface (sovereign default: Matrix)."""

    url: str | None = None
    token: str | None = None
    room_id: str | None = None
