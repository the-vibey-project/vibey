# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from tests.fakes.material_probe import ScriptedMaterialProbe
from vibey.infrastructure.gh.models.coordinate import Coordinate
from vibey.infrastructure.gh.services.pipeline import Pipeline


def test_the_material_probe_fake_answers_stamped_coordinates_and_records_calls() -> None:
    probe = ScriptedMaterialProbe(Coordinate("network", "stability", 0.5, "s"))
    stages = Pipeline().path("main", "develop-validation")

    (reading,) = probe.measure(stages, offline=False, at=7.0)

    assert (reading.value, reading.measured_at) == (0.5, 7.0)
    assert probe.calls == [(("develop-validation", "main"), False, 7.0)]
