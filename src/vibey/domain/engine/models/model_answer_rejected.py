# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import TYPE_CHECKING

from vibey.domain.engine.models.failure_class import FailureClass

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.classified_failure import ClassifiedFailure


class ModelAnswerRejected(ClassifiedFailure, ValueError):
    """A model's answer broke the shape its caller requires, after one re-ask naming why.

    ENGINE, because the engine produced it: the work asked of it is sound and vibey read
    the answer correctly. Also a `ValueError`, so every caller that already treats a
    malformed answer as one keeps doing so.
    """

    failure_class = FailureClass.ENGINE

    def __init__(self, subject: str, violations: tuple[str, ...]) -> None:
        self.subject = subject
        self.violations = violations
        super().__init__(f"{subject} was rejected after a re-ask: " + "; ".join(violations))
