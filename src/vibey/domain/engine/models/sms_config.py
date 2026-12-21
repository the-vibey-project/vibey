# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SmsConfig:
    """`[sms]`: the SMS surface (gateway: Kannel; handsets: Fossify Messages)."""

    url: str | None = None
    username: str | None = None
    password: str | None = None
    sender: str | None = None
