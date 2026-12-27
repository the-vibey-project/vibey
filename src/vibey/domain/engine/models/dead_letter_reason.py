# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class DeadLetterReason(StrEnum):
    """Why a request was dead-lettered instead of answered."""

    MALFORMED = "malformed"
    WRONG_SURFACE = "wrong_surface"
    DELIVERY_LIMIT = "delivery_limit"
    RETRIES_EXHAUSTED = "retries_exhausted"
    FAILED = "failed"
    EXPIRED = "expired"
    OUTCOME_UNKNOWN = "outcome_unknown"
    KEY_REUSED = "key_reused"
