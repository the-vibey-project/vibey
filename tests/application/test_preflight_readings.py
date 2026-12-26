# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Probe readings reach the feasibility evaluator (#786)."""

from uuid import uuid4

from tests.fakes.engines import (
    RecordingPreflightHealthService,
    ScriptedFeasibilityEvaluator,
    ScriptedFeasibilityProbe,
)
from vibey.application.engine.contracts.coordinate_reading import CoordinateReading
from vibey.application.engine.contracts.feasibility_assessment import FeasibilityAssessment
from vibey.application.engine.services.conductor_preflight import ConductorPreflight
from vibey.application.engine.services.interfaces.feasibility_probe_interface import (
    FeasibilityProbeInterface,
)

_ASSESSMENT = FeasibilityAssessment("unknown", None, None, 0.0, 0, 0)


async def test_every_probe_is_read_for_the_project_in_order() -> None:
    project_id = uuid4()
    first = CoordinateReading("information", "availability", 1.0, "spec found")
    second = CoordinateReading("agency", "availability", None, "not looked")
    probes = (ScriptedFeasibilityProbe((first,)), ScriptedFeasibilityProbe((second,)))
    evaluator = ScriptedFeasibilityEvaluator(_ASSESSMENT)

    preflight = ConductorPreflight(
        health=RecordingPreflightHealthService([]), feasibility=evaluator, probes=probes
    )
    await preflight.run(project_id=project_id, adapters={})

    assert [call["readings"] for call in evaluator.calls] == [(first, second)]
    assert [probe.calls for probe in probes] == [[project_id], [project_id]]


async def test_no_probe_passes_no_readings() -> None:
    evaluator = ScriptedFeasibilityEvaluator(_ASSESSMENT)

    preflight = ConductorPreflight(
        health=RecordingPreflightHealthService([]), feasibility=evaluator
    )
    await preflight.run(project_id=uuid4(), adapters={})

    assert evaluator.calls[0]["readings"] == ()


def test_the_probe_port_is_satisfied_by_its_fake() -> None:
    assert isinstance(ScriptedFeasibilityProbe(), FeasibilityProbeInterface)
