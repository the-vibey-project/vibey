# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class EvidenceStatus(StrEnum):
    UNKNOWN = "unknown"
    ACTIVE = "active"
    BLOCKED = "blocked"
    FAILED = "failed"
    VERIFIED = "verified"
    PUBLISHED = "published"
