# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class AuthVerdict(StrEnum):
    PASS = "pass"  # nosec B105 - a verdict's name, not a password
    FAIL = "fail"
    UNKNOWN = "unknown"
