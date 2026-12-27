# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SeatCursor:
    """One adapter's SWRR state inside one loop, for one project (or the pinned/project-less
    bucket, keyed None by the caller). `order` is fixed the first time an adapter is seen for
    a project, so ties break by first-seen order, matching `default_adapter`'s claim to
    order 0 when it is the first candidate offered."""

    engine_id: str
    current: int
    order: int
