# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.infrastructure.gh.models.review_refused import ReviewRefused
from vibey.infrastructure.gh.services.review_outcome import ReviewOutcome


class ChunkTooLarge(ReviewRefused):
    """One indivisible part of a diff -- a file with no hunk boundary, one hunk with its
    file's header, or one line of an added hunk with its headers -- is larger than a chunk
    may carry. `whole` says the diff had no boundary to split at at all, so it is the diff
    itself that is too large."""

    def __init__(self, reason: str, *, whole: bool) -> None:
        super().__init__(reason, code=ReviewOutcome.DIFF_EXCEEDS_WINDOW)
        self.whole = whole
