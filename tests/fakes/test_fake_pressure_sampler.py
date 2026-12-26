# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from tests.fakes.pressure_sampler import ScriptedPressureSampler
from vibey.infrastructure.gh.models.pressure_reading import PressureReading
from vibey.infrastructure.gh.services.interfaces.pressure_sampler_interface import (
    PressureSamplerInterface,
)


def test_the_pressure_sampler_fake_states_readings_in_order_and_repeats_the_last() -> None:
    first = PressureReading(0.5, 1, 1.0, 2.0, 1.0, "linux")
    last = PressureReading(None, None, None, None, None, "linux")
    sampler = ScriptedPressureSampler(first, last)

    assert isinstance(sampler, PressureSamplerInterface)
    assert [sampler.sample(), sampler.sample(), sampler.sample()] == [first, last, last]
    assert sampler.calls == 3
