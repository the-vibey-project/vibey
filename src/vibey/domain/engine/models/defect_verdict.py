# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.services.failure_signature import FailureSignature


@dataclass(frozen=True, slots=True)
class DefectVerdict:
    """A job whose most recent failures were all one failure."""

    signature: FailureSignature
    identical: int
    """How many of the most recent failures, counted back from the latest, share it."""
