# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.infrastructure.gh.models.review_refused import ReviewRefused
from vibey.infrastructure.gh.services.review_outcome import ReviewOutcome


class ModelBusy(ReviewRefused):
    """The model answered, but was serving other work and did not come free in time.

    A queue, not a verdict on the request: the request was never started, so waiting and
    asking again (`TransportRetry`) can succeed where asking again after a slow answer
    cannot."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason, code=ReviewOutcome.MODEL_BUSY)
