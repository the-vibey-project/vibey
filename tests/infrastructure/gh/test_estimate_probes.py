# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The probes `vibey-gh estimate` runs, and the handler running them (#802)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pytest

from tests.fakes.fixed_probe_set import FixedProbeSet
from tests.infrastructure.gh.test_operation_estimate import _services, repo
from vibey.cli.gh.services.cli import Cli
from vibey.infrastructure.gh.models.estimate_config import EstimateConfig
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.agency_probe import AgencyProbe
from vibey.infrastructure.gh.services.estimate_probes import EstimateProbes
from vibey.infrastructure.gh.services.feasibility import Feasibility
from vibey.infrastructure.gh.services.hardware_series import HardwareSeries
from vibey.infrastructure.gh.services.interfaces.estimate_probes_interface import (
    EstimateProbesInterface,
)
from vibey.infrastructure.gh.services.network_probe import NetworkProbe
from vibey.infrastructure.gh.services.software_probe import SoftwareProbe

__all__ = ["repo"]

STAGES = Feasibility.stage_names()
ABSENT = "no-such-distribution-vibey-gh-tests"


def _args(**changed: object) -> argparse.Namespace:
    values: dict[str, object] = {
        "operation": "develop",
        "start": None,
        "json": False,
        "model": "",
        "base_url": "",
        "payload_bytes": 8192,
        "online": False,
        "journal": None,
        "no_journal": True,
    }
    return argparse.Namespace(**(values | changed))


def test_the_probe_composition_declares_its_seam() -> None:
    assert isinstance(EstimateProbes(), EstimateProbesInterface)
    assert isinstance(FixedProbeSet(), EstimateProbesInterface)


def test_the_default_probes_are_built_from_the_configuration(tmp_path: Path) -> None:
    cfg = GhConfig(
        root=tmp_path,
        estimate=EstimateConfig(
            pins=(("vibey", "3.0.0"),),
            endpoints=(("develop", ("tcp://127.0.0.1:1",)),),
        ),
    )
    probes = EstimateProbes().build(cfg, stage_names=STAGES, journal=None)
    assert [type(p) for p in probes] == [SoftwareProbe, AgencyProbe, NetworkProbe, HardwareSeries]
    software = probes[0]
    assert isinstance(software, SoftwareProbe) and software.pins == (("vibey", "3.0.0"),)


def test_an_endpoint_for_a_stage_the_pipeline_never_reaches_cannot_be_built(tmp_path: Path) -> None:
    cfg = GhConfig(
        root=tmp_path, estimate=EstimateConfig(endpoints=(("canary", ("tcp://127.0.0.1:1",)),))
    )
    with pytest.raises(ValueError, match="canary"):
        EstimateProbes().build(cfg, stage_names=STAGES, journal=None)


def test_the_command_runs_the_configured_probes(repo, capsys) -> None:
    root, _, runner = repo
    (root / ".vibey-gh.toml").write_text(f'[estimate.pins]\n"{ABSENT}" = "1.0"\n')
    Cli.main(["estimate", "--operation", "develop", "--json"], services=_services(runner))
    state = {row["coordinate"]: row for row in json.loads(capsys.readouterr().out)["state"]}
    assert state["software.stability"]["value"] == 0.0
    assert f"{ABSENT} pinned 1.0, not installed" in state["software.stability"]["source"]
    assert state["software.reliability"]["value"] == 0.0
    assert "drifted from its configuration" in state["software.reliability"]["source"]
    assert "offline" in state["agency.availability"]["source"]
    assert "[estimate.endpoints]" in state["network.availability"]["source"]
    assert "hardware sample(s)" in state["hardware.stability"]["source"]


def test_the_command_appends_one_hardware_sample_to_the_named_journal(repo, capsys) -> None:
    root, _, runner = repo
    journal = root / "series.jsonl"
    Cli.main(
        ["estimate", "--operation", "develop", "--journal", str(journal)],
        services=_services(runner),
    )
    kinds = [json.loads(line)["kind"] for line in journal.read_text().splitlines()]
    assert kinds == ["hardware_sample"]
    assert "series.jsonl" in capsys.readouterr().out


def test_no_journal_writes_no_hardware_sample(repo, capsys) -> None:
    root, _, runner = repo
    Cli.main(["estimate", "--operation", "develop", "--no-journal"], services=_services(runner))
    assert not (root / "default-journal.jsonl").exists()


def test_a_probe_that_cannot_be_built_is_a_usage_error(repo, capsys) -> None:
    probes = FixedProbeSet(error=ValueError("bad probe"))
    assert Cli._estimate(_args(), probes=probes) == 2
    assert "vibey-gh estimate: bad probe" in capsys.readouterr().err
    ((_, stage_names, journal),) = probes.calls
    assert stage_names == STAGES and journal is None
