# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What a replay wrote: the id mapping, the exclusions, and why it stopped (#1575)."""

from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.gh.models.replay_exclusion import ReplayExclusion
from vibey.infrastructure.gh.models.replayed_object import ReplayedObject


@dataclass(frozen=True)
class ReplayReport:
    """`problem` is empty exactly when everything planned was written."""

    objects: tuple[ReplayedObject, ...] = ()
    exclusions: tuple[ReplayExclusion, ...] = ()
    problem: str = ""
    #: `(class, source id)` of each planned object the target could not take, named in
    #: `exclusions`.
    skipped: tuple[tuple[str, str], ...] = ()
