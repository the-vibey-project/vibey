# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.infrastructure.gh.services.review_outcome import ReviewOutcome


class ReviewRefused(Exception):
    """A request that cannot fit, or a reply that cannot honestly carry a verdict.

    `str()` is the reason, in words the gate publishes after "the sovereign lane produced
    no verdict:" -- so it names what happened (the window, the reserve, what the model read,
    why it stopped) rather than the parse error it would otherwise surface as. `code` is
    the same reason in `vibey.infrastructure.gh.services.review_outcome`'s closed vocabulary, for a program to count.
    `parts` and `attempts` say how far the review got before it stopped -- the parts it was
    planned in and the requests it made -- so a record of no verdict still says that much.
    """

    def __init__(
        self,
        reason: str,
        *,
        code: str = ReviewOutcome.ANSWER_INCOMPLETE,
        parts: int = 0,
        attempts: int = 0,
    ) -> None:
        super().__init__(reason)
        self.code = code
        self.parts = parts
        self.attempts = attempts
