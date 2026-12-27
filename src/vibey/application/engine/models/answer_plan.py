# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class AnswerPlan:
    """What the operator may apply from `spec.answers`, and what it may not.

    Rejections are returned rather than dropped: the CR is a second write
    path into gates, and a second write path that silently ignores input
    is how an operator appears to work while doing nothing.
    """

    apply: tuple[tuple[UUID, Mapping[str, object]], ...]
    ignored: tuple[tuple[str, str], ...]
