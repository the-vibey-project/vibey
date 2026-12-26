# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What a project's contribution policy says about machine-authored contributions."""

from enum import StrEnum


class PolicyVerdict(StrEnum):
    DECLINES = "declines-machine-contributions"
    ALLOWS = "allows"
    UNKNOWN = "unknown"
