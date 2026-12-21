# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from typing import TYPE_CHECKING, Final

from vibey.domain.engine.services.interfaces.cdd_interface import CddInterface

if TYPE_CHECKING:
    from vibey.domain.engine.services.trajectory_classifier import TrajectoryClassifier


class Cdd(CddInterface):
    """The CDD distance D(R) and the trajectory an iteration took (ADR-0039, sub-doctrine 9.c).

    Every iteration of the enclosing development loop "explicitly classifies the trajectory as
    converging, neutral or diverging". The distance it classifies is

        D(R) = unverified criteria + failing checks + unresolved blockers
               + unreviewed or unrelated repository changes

    measured at four scopes: project, phase, epic and item. A part that was not measured is `None`:
    reported, never counted as zero, because "unknown parent context remains unknown and is reported,
    never invented". A verdict is never completion evidence by itself; this module only names what an
    iteration moved.

    Pure: no I/O, no clock. Recording a trajectory is the build loop's job.
    """

    _PARTS: Final = (
        "unverified_criteria",
        "failing_checks",
        "unresolved_blockers",
        "unrelated_changes",
    )

    @classmethod
    @functools.cache
    def trajectories(cls) -> TrajectoryClassifier:
        from vibey.domain.engine.services.trajectory_classifier import TrajectoryClassifier

        return TrajectoryClassifier()

    """Stateless, so one instance serves every caller."""
