# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A pressure sampler that states scripted readings (#795)."""

from vibey.infrastructure.gh.models.pressure_reading import PressureReading


class ScriptedPressureSampler:
    """Implements `PressureSamplerInterface`: readings in order, repeating the last."""

    def __init__(self, first: PressureReading, *rest: PressureReading) -> None:
        self._readings = [first, *rest]
        self.calls = 0

    def sample(self) -> PressureReading:
        self.calls += 1
        if len(self._readings) > 1:
            return self._readings.pop(0)
        return self._readings[0]
