# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class UnbumpPlan:
    """What an un-bump returns to normal order: the target first, then every pulled job
    the remaining named jobs no longer need, in claim order."""

    target: UUID
    moved: tuple[UUID, ...]
    """The jobs the un-bump itself clears: the target, then the pulled jobs the
    remaining named jobs no longer need because the target left, in claim order."""
    swept: tuple[UUID, ...] = ()
    """Lane members the lane no longer derived before this request, cleared by it."""
    skipped: tuple[UUID, ...] = ()
    """Jobs it would clear but will not write, their phase unknown to this vibey."""
