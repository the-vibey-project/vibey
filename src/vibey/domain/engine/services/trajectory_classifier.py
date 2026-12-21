# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.engine.models.trajectory import Trajectory
from vibey.domain.engine.services.cdd_distance import CddDistance
from vibey.domain.engine.services.interfaces.trajectory_classifier_interface import (
    TrajectoryClassifierInterface,
)


class TrajectoryClassifier(TrajectoryClassifierInterface):
    """Classifies how an iteration moved D(R). Stateless."""

    def classify(self, previous: CddDistance | None, current: CddDistance) -> Trajectory:
        # 1. Nothing to converge from: the first measurement gathers evidence.
        if previous is None:
            return Trajectory.NEUTRAL
        before, after = previous._parts(), current._parts()
        # 2. The iteration loses a previously established fact.
        if any(old is not None and new is None for old, new in zip(before, after, strict=True)):
            return Trajectory.DIVERGING
        # 3. Over the parts known in both, the distance moved.
        common = [(old, new) for old, new in zip(before, after, strict=True) if old is not None]
        delta = sum(new - old for old, new in common if new is not None)
        if delta < 0:
            return Trajectory.CONVERGING
        if delta > 0:
            return Trajectory.DIVERGING
        # 4. No movement, but a discovery step replaced an unknown.
        if any(old is None and new is not None for old, new in zip(before, after, strict=True)):
            return Trajectory.CONVERGING
        # 5. Nothing moved.
        return Trajectory.NEUTRAL
