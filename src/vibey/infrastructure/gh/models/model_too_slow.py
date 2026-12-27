# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.infrastructure.gh.models.review_refused import ReviewRefused
from vibey.infrastructure.gh.services.review_outcome import ReviewOutcome


class ModelTooSlow(ReviewRefused):
    """The model was free when the request started, and it still did not finish in time.

    Slow on this input, not unreachable and not busy: at temperature 0 the same request
    reads and reasons the same way again -- PR #1312's two attempts wrote 9,943 and 10,017
    tokens before the same cut-off -- so it is never retried."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason, code=ReviewOutcome.MODEL_TIMEOUT)
