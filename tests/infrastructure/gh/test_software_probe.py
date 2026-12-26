# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`SoftwareProbe`: pins against installed versions, and managed-automation drift (#801)."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.fakes.automation_drift import ScriptedAutomationDrift
from tests.fakes.installed_distributions import ScriptedDistributions
from vibey.infrastructure.gh.models.coordinate import Coordinate
from vibey.infrastructure.gh.models.estimate_config import EstimateConfig
from vibey.infrastructure.gh.models.fallback_pin import FallbackPin
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.interfaces.managed_automation_drift_interface import (
    ManagedAutomationDriftInterface,
)
from vibey.infrastructure.gh.services.interfaces.material_probe_interface import (
    MaterialProbeInterface,
)
from vibey.infrastructure.gh.services.interfaces.software_probe_interface import (
    SoftwareProbeInterface,
)
from vibey.infrastructure.gh.services.managed_automation_drift import ManagedAutomationDrift
from vibey.infrastructure.gh.services.software_probe import SoftwareProbe

PINS = (("vibey", "3.0.0"), ("ruff", "0.16.3"))


def measured(
    tmp_path: Path,
    *,
    pins: tuple[tuple[str, str], ...] = (),
    versions: dict[str, str] | None = None,
    drift: ScriptedAutomationDrift | None = None,
) -> tuple[Coordinate, Coordinate]:
    probe = SoftwareProbe(
        GhConfig(root=tmp_path),
        pins=pins,
        distributions=ScriptedDistributions(versions),
        drift=drift or ScriptedAutomationDrift(),
    )
    return probe.measure((), offline=True, at=5.0)


class RecordingResolver:
    """Answers a floating pin and keeps every configuration it was asked about."""

    def __init__(self) -> None:
        self.asked: list[GhConfig] = []

    def resolve(self, cfg: GhConfig) -> FallbackPin:
        self.asked.append(cfg)
        return FallbackPin(None)


def test_the_probe_declares_its_seams(tmp_path: Path) -> None:
    probe = SoftwareProbe(GhConfig(root=tmp_path), pins=PINS)

    assert isinstance(probe, SoftwareProbeInterface)
    assert isinstance(probe, MaterialProbeInterface)
    assert isinstance(ManagedAutomationDrift(), ManagedAutomationDriftInterface)
    assert probe.pins == PINS


def test_pins_held_at_their_version_are_stable(tmp_path: Path) -> None:
    stability, _ = measured(tmp_path, pins=PINS, versions={"vibey": "3.0.0", "ruff": "0.16.3"})

    assert (stability.material, stability.prop) == ("software", "stability")
    assert (stability.value, stability.measured_at) == (1.0, 5.0)
    assert stability.source == "pins: 2 of 2 installed at the pinned version"


def test_drifted_and_missing_pins_are_named(tmp_path: Path) -> None:
    none_held, _ = measured(tmp_path, pins=PINS, versions={"vibey": "2.1.0"})
    half_held, _ = measured(tmp_path, pins=PINS, versions={"vibey": "3.0.0"})

    assert none_held.value == 0.0
    assert "vibey pinned 3.0.0, 2.1.0 installed" in none_held.source
    assert "ruff pinned 0.16.3, not installed" in none_held.source
    assert half_held.value == 0.5


def test_no_pins_is_unknown_and_says_why(tmp_path: Path) -> None:
    stability, _ = measured(tmp_path)

    assert stability.value is None
    assert stability.source == (
        "no pins declared: [estimate.pins] names no distribution, so version drift cannot be"
        " measured"
    )


def test_matching_automation_is_reliable(tmp_path: Path) -> None:
    drift = ScriptedAutomationDrift()

    _, reliability = measured(tmp_path, drift=drift)

    assert (reliability.material, reliability.prop) == ("software", "reliability")
    assert reliability.value == 1.0
    assert "matches what the configuration renders" in reliability.source
    assert drift.calls == [GhConfig(root=tmp_path)]


def test_drifted_automation_is_named(tmp_path: Path) -> None:
    drift = ScriptedAutomationDrift("a is missing", "b is out of date", "c", "d")

    _, reliability = measured(tmp_path, drift=drift)
    _, short = measured(tmp_path, drift=ScriptedAutomationDrift("a is missing"))

    assert reliability.value == 0.0
    assert "(4 problem(s)): a is missing; b is out of date; c; and 1 more" in reliability.source
    assert short.source.endswith("(1 problem(s)): a is missing")


@pytest.mark.parametrize("error", [OSError("denied"), ValueError("denied")])
def test_automation_that_cannot_be_compared_is_unknown(tmp_path: Path, error: Exception) -> None:
    _, reliability = measured(tmp_path, drift=ScriptedAutomationDrift(error=error))

    assert reliability.value is None
    assert reliability.source.endswith("denied")


def test_offline_changes_nothing(tmp_path: Path) -> None:
    probe = SoftwareProbe(
        GhConfig(root=tmp_path),
        pins=PINS,
        distributions=ScriptedDistributions(),
        drift=ScriptedAutomationDrift(),
    )

    assert probe.measure((), offline=True, at=1.0) == probe.measure((), offline=False, at=1.0)


def test_the_real_drift_check_reads_the_repository(tmp_path: Path) -> None:
    resolver = RecordingResolver()
    cfg = GhConfig(root=tmp_path)

    problems = ManagedAutomationDrift(resolver).problems(cfg)

    assert ".githooks/commit-msg is missing" in problems
    assert not any("core.hooksPath" in problem for problem in problems)
    assert resolver.asked == [cfg]
    assert ManagedAutomationDrift().problems(cfg)


def test_the_pins_are_configuration(tmp_path: Path) -> None:
    (tmp_path / ".vibey-gh.toml").write_text('[estimate.pins]\nvibey = "3.0.0"\n', encoding="utf-8")

    assert InfrastructureGhConfig.load_config(tmp_path).estimate.pins == (("vibey", "3.0.0"),)
    assert EstimateConfig().pins == ()


@pytest.mark.parametrize(
    ("table", "error", "message"),
    [
        ({"pins": "vibey"}, TypeError, "estimate.pins must be a table"),
        ({"pins": {"vibey": " "}}, ValueError, "non-empty version string"),
        ({"pins": {"vibey": 3}}, ValueError, "non-empty version string"),
        ({"pins": {"": "1"}}, ValueError, "estimate.pins entries must be non-empty"),
    ],
)
def test_malformed_pins_are_refused(
    table: dict[str, object], error: type[Exception], message: str
) -> None:
    with pytest.raises(error, match=message):
        EstimateConfig.from_table(table)


def test_a_distribution_pinned_twice_is_refused() -> None:
    with pytest.raises(ValueError, match="entries must be unique"):
        EstimateConfig(pins=(("a", "1"), ("a", "2")))
