# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey-gh estimate` (#134): two coordinates measured by the fit, sixteen honestly
unknown, the whole path judged, the duration from the shared estimator, cost unknown."""

from __future__ import annotations

import dataclasses
import functools
import json
from pathlib import Path

import pytest

from tests.fakes.material_probe import ScriptedMaterialProbe
from vibey.cli.gh.contracts.cli_services import CliServices
from vibey.cli.gh.services.cli import Cli
from vibey.infrastructure.gh.models.coordinate import Coordinate
from vibey.infrastructure.gh.models.machine import Machine
from vibey.infrastructure.gh.models.model import Model
from vibey.infrastructure.gh.services.feasibility import Feasibility
from vibey.infrastructure.gh.services.fitloop import Fitloop
from vibey.infrastructure.gh.services.interfaces.material_probe_interface import (
    MaterialProbeInterface,
)
from vibey.infrastructure.gh.services.interfaces.measured_cost_interface import (
    MeasuredCostInterface,
)
from vibey.infrastructure.gh.services.interfaces.operation_estimator_interface import (
    OperationEstimatorInterface,
)
from vibey.infrastructure.gh.services.measured_cost import MeasuredCost
from vibey.infrastructure.gh.services.ollama_model_sampler import OllamaModelSampler
from vibey.infrastructure.gh.services.operation_estimate import OperationEstimate
from vibey.infrastructure.gh.services.operation_estimator import OperationEstimator
from vibey.infrastructure.gh.services.pipeline import Pipeline
from vibey.infrastructure.gh.services.stage import Stage

MACHINE = Machine(total_gb=25.77, free_gb=2.97, swap_used_gb=6.5, swap_total_gb=7.0)
MODEL = Model(name="qwen2.5-coder:14b", size_gb=10.52, context_length=9390)
LOCAL = "http://127.0.0.1:11434"


class Machines:
    """A memory sampler that states a fixed machine."""

    def __init__(self, machine: Machine = MACHINE) -> None:
        self.machine = machine

    def sample(self) -> Machine:
        return self.machine


class Models:
    """A model sampler that states a fixed model -- or none -- and counts its reads."""

    def __init__(self, model: Model | None = MODEL) -> None:
        self.model = model
        self.asked: list[str] = []

    def sample(self, name: str) -> Model | None:
        self.asked.append(name)
        return self.model


def _estimator(
    *,
    machine: Machine = MACHINE,
    model: Model | None = MODEL,
    base_url: str = LOCAL,
    offline: bool = True,
    journal: Path | None = None,
    pipeline: Pipeline | None = None,
    phi_fit: object = None,
    models: Models | None = None,
    billing_ledger: Path | None = None,
    billing_cycle: int | None = None,
) -> OperationEstimator:
    return OperationEstimator(
        "qwen2.5-coder:14b",
        base_url=base_url,
        offline=offline,
        journal=journal,
        pipeline=pipeline,
        machine_sampler=Machines(machine),
        model_sampler=models or Models(model),
        clock=lambda: 1_800_000_000.0,
        billing_ledger=billing_ledger,
        billing_cycle=billing_cycle,
        phi_fit=phi_fit,  # type: ignore[arg-type]
    )


def _write_journal(path: Path, *entries: dict) -> Path:
    path.write_text("".join(json.dumps(entry) + "\n" for entry in entries), encoding="utf-8")
    return path


# -- the two measured coordinates --------------------------------------------------------


def test_the_estimator_declares_its_seam():
    assert isinstance(_estimator(), OperationEstimatorInterface)


def test_the_fit_measures_hardware_and_software_availability_and_nothing_else():
    result = _estimator().estimate("develop")
    hardware = result.state.get("hardware", "availability")
    software = result.state.get("software", "availability")
    assert hardware.value == 1.0 and software.value == 1.0
    assert hardware.measured_at == software.measured_at == 1_800_000_000.0
    assert "32.77 GB ceiling (25.77 GB memory + 7.0 GB paging)" in hardware.source
    assert "3.47 GB available now" in hardware.source
    assert software.source == f"runner at {LOCAL} holds qwen2.5-coder:14b (loaded)"
    # The other sixteen are unknown -- none is defaulted to healthy.
    assert result.state.measured == 2
    assert (
        result.verdict.verdict == Feasibility.UNKNOWN
        and result.exit_code == OperationEstimate.EXIT_CODES[Feasibility.UNKNOWN] == 3
    )


def test_a_model_on_disk_is_held_but_its_size_is_a_lower_bound():
    cold = Model(name="qwen2.5-coder:14b", size_gb=8.99, context_length=32768, resident=False)
    result = _estimator(model=cold).estimate("develop")
    assert "(on disk, not loaded)" in result.state.get("software", "availability").source
    assert "(weights on disk: a lower bound)" in result.state.get("hardware", "availability").source


def test_a_model_the_machine_cannot_host_is_a_measured_no_at_the_first_stage_needing_it():
    huge = Model(name="llama:405b", size_gb=229.0, context_length=8192)
    result = _estimator(model=huge).estimate("develop")
    hardware = result.state.get("hardware", "availability")
    assert hardware.value == pytest.approx(32.77 / 229.0, abs=1e-4) and hardware.value < 1
    assert result.verdict.verdict == Feasibility.NO and result.verdict.blocked_at == "install"
    assert result.exit_code == 1


def test_a_model_a_hair_over_the_ceiling_never_reads_as_peak():
    """Rounded down when short, so the estimate can never call a machine able to host a
    model the fit calculus declares the floor for."""
    over = Model(name="m", size_gb=32.7701, context_length=1)
    value = _estimator(model=over).estimate("install").state.get("hardware", "availability").value
    assert value is not None and value < 1.0


def test_a_model_of_no_size_fits_anywhere():
    empty = Model(name="m", size_gb=0.0, context_length=1)
    result = _estimator(model=empty).estimate("install")
    assert result.state.get("hardware", "availability").value == 1.0


def test_an_unreadable_machine_leaves_hardware_unknown_not_empty():
    unreadable = Machine(
        total_gb=0.0, free_gb=0.0, swap_used_gb=0.0, swap_total_gb=0.0, readable=False
    )
    hardware = (
        _estimator(machine=unreadable).estimate("install").state.get("hardware", "availability")
    )
    assert hardware.value is None and "not an empty machine" in hardware.source


def test_a_model_the_runner_did_not_report_is_unknown_on_both_sides():
    result = _estimator(model=None).estimate("install")
    software = result.state.get("software", "availability")
    hardware = result.state.get("hardware", "availability")
    assert software.value is None and hardware.value is None
    assert "does not say which" in software.source and "unknown, not zero" in software.source
    assert "size is unknown" in hardware.source
    assert result.verdict.verdict == Feasibility.UNKNOWN


# -- offline by default ------------------------------------------------------------------


@pytest.mark.parametrize(
    "url, local",
    [
        ("http://127.0.0.1:11434", True),
        ("http://localhost:11434", True),
        ("http://ollama.localhost", True),
        ("http://[::1]:11434", True),
        ("http://127.8.8.8", True),
        ("http://10.0.0.5:11434", False),
        ("http://gpu-box.lan:11434", False),
        ("not a url", False),
    ],
)
def test_only_this_machine_counts_as_local(url, local):
    assert OperationEstimator.is_local(url) is local


def test_offline_never_reads_a_runner_on_another_machine():
    models = Models()
    result = _estimator(base_url="http://10.0.0.5:11434", models=models).estimate("install")
    assert models.asked == [] and not result.runner_read and result.offline
    software = result.state.get("software", "availability")
    assert software.value is None and "estimate is offline" in software.source
    assert "--online" in software.source


def test_online_reads_it():
    models = Models()
    result = _estimator(base_url="http://10.0.0.5:11434", offline=False, models=models).estimate(
        "install"
    )
    assert models.asked == ["qwen2.5-coder:14b"] and result.runner_read and not result.offline


def test_a_path_that_is_not_one_is_refused_before_anything_is_measured():
    models = Models()
    with pytest.raises(ValueError, match="not a stage"):
        _estimator(models=models).estimate("promote")
    assert models.asked == []


# -- duration: the one estimator, over the fit journal -----------------------------------


def test_duration_is_projected_from_the_fit_journals_observations(tmp_path):
    journal = _write_journal(
        tmp_path / "fit.jsonl",
        {
            "kind": "observation",
            "payload_bytes": 1024,
            "elapsed_s": 60.0,
            "concurrent": 1,
            "model": "qwen2.5-coder:14b",
        },
        {
            "kind": "observation",
            "payload_bytes": 11264,
            "elapsed_s": 160.0,
            "concurrent": 1,
            "model": "qwen2.5-coder:14b",
        },
        # Another model's timing, and a projection, must not move this one's estimate.
        {
            "kind": "observation",
            "payload_bytes": 1024,
            "elapsed_s": 9999.0,
            "concurrent": 1,
            "model": "llama:70b",
        },
        {"kind": "decision", "projected_service_s": 1.0, "model": "qwen2.5-coder:14b"},
    )
    result = _estimator(journal=journal).estimate("develop", payload_bytes=8192)
    assert result.duration.value == pytest.approx(130.0) and result.duration.n == 2
    assert result.duration.basis == "linear"
    assert "130.0s for 8192 bytes on qwen2.5-coder:14b (linear, n=2" in "\n".join(result.lines())
    # Read, never written: an estimate is not an admission.
    assert journal.read_text(encoding="utf-8").count("\n") == 4


def test_without_observations_the_duration_is_unknown_and_says_where_it_looked(tmp_path):
    result = _estimator(journal=tmp_path / "empty.jsonl").estimate("develop")
    assert result.duration.value is None
    assert f"(journal {tmp_path / 'empty.jsonl'})" in "\n".join(result.lines())
    no_journal = _estimator(journal=None).estimate("develop")
    assert "(no journal)" in "\n".join(no_journal.lines())


# -- the report --------------------------------------------------------------------------


def test_the_report_leads_with_the_verdict_and_states_every_unknown():
    text = "\n".join(_estimator().estimate("develop").lines())
    assert (
        "operation 'develop' from 'install' — install → interview → feature-branch → develop"
        in text
    )
    assert (
        "feasible: UNKNOWN — 4 of 6 required coordinate(s) unmeasured; none measured short" in text
    )
    assert f"cost: unknown — {OperationEstimate.COST_REASON}" in text
    assert f"duration: unknown for the stages — {OperationEstimate.STAGE_DURATION_REASON}" in text
    assert "confidence: 0.3333 — 2 of 6 required coordinate(s) measured; 2 of 18 in all" in text
    assert "shortfalls: none measured" in text
    lines = text.splitlines()
    unknown = [line for line in lines if " unknown — " in line and "needed at" in line]
    # Agency first.
    assert unknown[0].endswith(
        "unknown — agency.availability, needed at install, feature-branch, develop"
    )
    assert "repair ranking: no gradient yet: 0 of 30 graded runs" in text
    assert any(line.startswith("  hardware     availability  1  d=0") for line in lines)
    assert "at 2027-01-15T08:00:00Z" in text
    assert any(line.startswith("  install              UNKNOWN") for line in lines)


def test_a_measured_no_names_the_stage_and_the_first_shortfall():
    huge = Model(name="llama:405b", size_gb=229.0, context_length=8192)
    text = "\n".join(_estimator(model=huge).estimate("install").lines())
    assert "feasible: NO — blocked at stage 'install'; first: hardware.availability 0.143" in text
    assert "shortfall — hardware.availability 0.143" in text


def test_yes_when_every_required_coordinate_is_measured():
    pipeline = Pipeline(
        (Stage.needing("local-review", "the sovereign lane", "hardware", "software"),)
    )
    result = _estimator(pipeline=pipeline).estimate("local-review")
    assert result.verdict.verdict == Feasibility.YES and result.exit_code == 0
    text = "\n".join(result.lines())
    assert "feasible: YES" in text and "every requirement met" in text


def test_the_json_carries_every_basis_and_every_unknown_as_null():
    data = _estimator().estimate("main", start="develop-validation").as_dict()
    assert json.loads(json.dumps(data)) == data
    assert data["operation"] == "main" and data["from"] == "develop-validation"
    assert data["stages"] == ["develop-validation", "main"]
    assert data["feasible"] == Feasibility.UNKNOWN and data["blocked_at"] is None
    assert data["cost"] == {
        "value": None,
        "reason": OperationEstimate.COST_REASON,
        "measured": MeasuredCost().as_dict(),
    }
    assert data["repair"]["ranking"] is None and data["repair"]["required_n"] == 30
    assert data["duration"]["stages_s"] is None and data["duration"]["local_service_s"] is None
    assert data["duration"]["journal"] is None
    assert data["measured"] == {"required": 4, "required_measured": 0, "coordinates": 2, "of": 18}
    assert data["unknowns"][0]["coordinate"] == "agency.availability"
    assert len(data["state"]) == 18
    hardware = next(c for c in data["state"] if c["coordinate"] == "hardware.availability")
    assert hardware["value"] == 1.0 and hardware["distance"] == 0.0
    assert data["stage_verdicts"][1] == {
        "stage": "main",
        "verdict": Feasibility.UNKNOWN,
        "gaps": ["network.availability", "agency.availability"],
    }
    assert data["runner"] == LOCAL and data["runner_read"] is True and data["offline"] is True


def test_the_json_names_the_journal_it_read_and_every_shortfall(tmp_path):
    huge = Model(name="llama:405b", size_gb=229.0, context_length=8192)
    data = _estimator(model=huge, journal=tmp_path / "j.jsonl").estimate("install").as_dict()
    assert data["duration"]["journal"] == str(tmp_path / "j.jsonl")
    assert data["shortfalls"][0]["coordinate"] == "hardware.availability"
    assert data["shortfalls"][0]["minimum"] == 1.0


def test_a_time_that_was_never_recorded_is_said_to_be_so():
    assert OperationEstimate._utc(None) == "an unrecorded time"


# -- the command -------------------------------------------------------------------------


@pytest.fixture
def repo(monkeypatch, tmp_path):
    """A repository of its own, and the default journal kept inside the test."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".vibey-gh.toml").write_text("")
    monkeypatch.setenv(Fitloop.JOURNAL_ENV, str(tmp_path / "default-journal.jsonl"))
    monkeypatch.delenv("VIBEY_OLLAMA_URL", raising=False)
    models = Models()
    return tmp_path, models, _StubRunner(models)


def _services(runner: _StubRunner) -> CliServices:
    """The command over this machine stand-in and the stubbed model runner."""
    return CliServices(
        operation_estimator=functools.partial(
            OperationEstimator, machine_sampler=Machines(), runner=runner
        )
    )


class _StubRunner:
    """Stands in for `fit.OllamaModelSampler`: keeps its `resolve_base_url`, and hands out
    the test's model sampler instead of a socket."""

    def __init__(self, models: Models) -> None:
        self.models = models
        self.urls: list[str] = []
        self.resolve_base_url = OllamaModelSampler.resolve_base_url

    def __call__(self, base_url: str) -> Models:
        self.urls.append(base_url)
        return self.models


def test_the_command_reports_and_exits_unknown(repo, capsys):
    runner = repo[2]
    assert Cli.main(["estimate", "--operation", "develop"], services=_services(runner)) == 3
    out = capsys.readouterr().out
    assert "feasible: UNKNOWN" in out and "hardware     availability  1" in out
    assert "default-journal.jsonl" in out


def test_the_command_speaks_json(repo, capsys):
    runner = repo[2]
    assert (
        Cli.main(
            ["estimate", "--operation", "main", "--from", "main", "--json"],
            services=_services(runner),
        )
        == 3
    )
    data = json.loads(capsys.readouterr().out)
    assert data["stages"] == ["main"] and data["feasible"] == Feasibility.UNKNOWN


def test_the_command_exits_one_on_a_measured_no(repo, capsys):
    _, models, runner = repo
    models.model = Model(name="llama:405b", size_gb=229.0, context_length=8192)
    assert Cli.main(["estimate", "--operation", "install"], services=_services(runner)) == 1
    assert "feasible: NO" in capsys.readouterr().out


def test_the_command_exits_zero_only_on_yes(repo, capsys):
    runner = repo[2]
    root = repo[0]
    (root / ".vibey-gh.toml").write_text(
        '[estimate]\nstages = ["local-review"]\n'
        '[estimate.requirements.local-review]\n"hardware.availability" = 1\n'
    )
    assert Cli.main(["estimate", "--operation", "local-review"], services=_services(runner)) == 0
    assert "feasible: YES" in capsys.readouterr().out


def test_an_unknown_stage_is_a_usage_error_naming_the_real_ones(repo, capsys):
    runner = repo[2]
    assert Cli.main(["estimate", "--operation", "promote"], services=_services(runner)) == 2
    err = capsys.readouterr().err
    assert "'promote' is not a stage" in err and "main-validation" in err


def test_a_configuration_that_cannot_be_judged_is_a_usage_error(repo, capsys):
    runner = repo[2]
    root = repo[0]
    (root / ".vibey-gh.toml").write_text('[estimate]\nstages = ["canary"]\n')
    assert Cli.main(["estimate", "--operation", "canary"], services=_services(runner)) == 2
    assert "'canary' has no requirement vector" in capsys.readouterr().err


def test_the_model_and_runner_follow_the_local_lane_unless_told_otherwise(repo, monkeypatch):
    root, models, runner = repo

    (root / ".vibey-gh.toml").write_text(
        '[pr_automation.fallback]\nmodel = "qwen3:14b"\nbase_url = "http://localhost:9999"\n'
    )
    Cli.main(["estimate", "--operation", "install"], services=_services(runner))
    assert models.asked[-1] == "qwen3:14b" and runner.urls[-1] == "http://localhost:9999"

    (root / ".vibey-gh.toml").write_text('[estimate]\nmodel = "gpt-oss:20b"\n')
    Cli.main(["estimate", "--operation", "install"], services=_services(runner))
    assert models.asked[-1] == "gpt-oss:20b"

    Cli.main(
        ["estimate", "--operation", "install", "--model", "m", "--base-url", "http://[::1]:1"],
        services=_services(runner),
    )
    assert models.asked[-1] == "m" and runner.urls[-1] == "http://[::1]:1"


def test_a_remote_runner_is_read_only_when_the_command_is_online(repo, capsys):
    root, models, runner = repo
    remote = ["--base-url", "http://10.0.0.5:11434"]
    Cli.main(["estimate", "--operation", "install", *remote], services=_services(runner))
    assert models.asked == []
    assert "estimate is offline" in capsys.readouterr().out

    Cli.main(
        ["estimate", "--operation", "install", *remote, "--online"], services=_services(runner)
    )
    assert len(models.asked) == 1

    (root / ".vibey-gh.toml").write_text("[estimate]\noffline = false\n")
    Cli.main(["estimate", "--operation", "install", *remote], services=_services(runner))
    assert len(models.asked) == 2


def test_the_journal_is_chosen_like_the_fits(repo, capsys):
    runner = repo[2]
    root = repo[0]
    journal = _write_journal(
        root / "mine.jsonl",
        {
            "kind": "observation",
            "payload_bytes": 8192,
            "elapsed_s": 42.0,
            "concurrent": 1,
            "model": "gpt-oss:20b",
        },
    )
    Cli.main(
        ["estimate", "--operation", "install", "--journal", str(journal), "--json"],
        services=_services(runner),
    )
    assert json.loads(capsys.readouterr().out)["duration"]["local_service_s"] == 42.0

    Cli.main(
        ["estimate", "--operation", "install", "--no-journal", "--json"], services=_services(runner)
    )
    duration = json.loads(capsys.readouterr().out)["duration"]
    assert duration["journal"] is None and duration["local_service_s"] is None


def test_estimate_is_a_capability_on_every_surface():
    from vibey.cli.gh.services.surfaces import Surfaces

    assert "estimate" in Surfaces.CAPABILITIES
    assert Surfaces.parity()["estimate"] == Surfaces.SURFACES


# -- the measured history of both lanes (#792) ---------------------------------------------


def _probed(*probes: MaterialProbeInterface, offline: bool = True) -> OperationEstimator:
    return OperationEstimator(
        "qwen2.5-coder:14b",
        base_url=LOCAL,
        offline=offline,
        machine_sampler=Machines(),
        model_sampler=Models(),
        clock=lambda: 1_800_000_000.0,
        probes=probes,
    )


def test_the_probe_seam_is_declared():
    assert isinstance(ScriptedMaterialProbe(), MaterialProbeInterface)


def test_probes_join_the_state_before_the_verdict():
    probe = ScriptedMaterialProbe(
        Coordinate("network", "availability", 1.0, "probe: every endpoint answered"),
        Coordinate("agency", "availability", 0.0, "probe: no merge rights"),
    )

    result = _probed(probe).estimate("develop")

    assert result.state.measured == 4
    assert result.state.get("network", "availability").measured_at == 1_800_000_000.0
    assert result.verdict.verdict == Feasibility.NO
    assert result.verdict.blocked_at == "install"
    assert result.verdict.shortfalls[0].name == "agency.availability"


def test_every_probe_is_asked_about_the_path_with_the_switch_and_the_moment():
    probe = ScriptedMaterialProbe()

    _probed(probe).estimate("main", start="develop-validation")
    _probed(probe, offline=False).estimate("main", start="main")

    assert probe.calls == [
        (("develop-validation", "main"), True, 1_800_000_000.0),
        (("main",), False, 1_800_000_000.0),
    ]


def test_a_probe_never_replaces_what_the_fit_measured():
    probe = ScriptedMaterialProbe(Coordinate("hardware", "availability", 0.0, "probe: wrong"))

    hardware = _probed(probe).estimate("develop").state.get("hardware", "availability")

    assert hardware.value == 1.0
    assert hardware.source.startswith("fit: ")


def test_a_later_probe_replaces_an_earlier_reading():
    first = ScriptedMaterialProbe(Coordinate("network", "availability", 0.5, "first"))
    second = ScriptedMaterialProbe(Coordinate("network", "availability", 1.0, "second"))

    reading = _probed(first, second).estimate("develop").state.get("network", "availability")

    assert (reading.value, reading.source) == (1.0, "second")


def test_without_probes_the_estimate_is_the_fit_alone():
    assert _estimator().estimate("develop").state.measured == 2


# -- the measured history of both lanes (#792) ---------------------------------------------


def test_measured_cost_shows_both_lanes_apart():
    cost = MeasuredCost(2.5, 2.0, 60.0, Path(".vibey/billing-ledger.jsonl"))
    assert cost.describe() == (
        "paid lane $2.50, local lane 2.0 generation-seconds, over 60s of"
        " .vibey/billing-ledger.jsonl"
    )
    assert cost.as_dict() == {
        "paid_dollars": 2.5,
        "generation_seconds": 2.0,
        "window_seconds": 60.0,
        "ledger": ".vibey/billing-ledger.jsonl",
        "problems": [],
        "cycle": None,
        "paid_reason": None,
        "generation_reason": None,
    }


def test_measured_cost_says_which_lane_is_unknown():
    text = MeasuredCost(None, 2.0, None, Path("b.jsonl")).describe()
    assert "paid lane unknown" in text and "an untimed window" in text
    assert "unknown generation-seconds" in MeasuredCost(2.5, None, 60.0, Path("b.jsonl")).describe()


def test_measured_cost_with_nothing_measured_names_why():
    problems = ("billing ledger unavailable at b.jsonl: missing",)
    assert MeasuredCost(ledger=Path("b.jsonl"), problems=problems).describe() == (
        "unknown — billing ledger unavailable at b.jsonl: missing (b.jsonl)"
    )
    empty = MeasuredCost(ledger=Path("b.jsonl")).describe()
    assert "holds no spend and no timed local turn" in empty


def test_measured_cost_appends_its_problems():
    cost = MeasuredCost(1.0, 2.0, 3.0, Path("b.jsonl"), ("1 of 3 local turn(s) untimed",))
    assert cost.describe().endswith(" — 1 of 3 local turn(s) untimed")


def test_no_measured_cost_is_not_read():
    assert MeasuredCost().describe().startswith("not read")
    assert MeasuredCost().as_dict()["ledger"] is None


def test_the_report_shows_measured_cost_under_an_unknown_c_of_o():
    cost = MeasuredCost(2.5, 2.0, 60.0, Path("b.jsonl"))
    estimate = dataclasses.replace(_estimator().estimate("develop"), cost=cost)
    lines = estimate.lines()
    at = lines.index(f"vibey-gh estimate: cost: unknown — {OperationEstimate.COST_REASON}")
    assert lines[at + 1].startswith("vibey-gh estimate: cost measured: paid lane $2.50")
    assert estimate.as_dict()["cost"]["value"] is None
    assert estimate.as_dict()["cost"]["measured"]["paid_dollars"] == 2.5


def test_measured_cost_satisfies_its_seam():
    assert isinstance(MeasuredCost(), MeasuredCostInterface)


# -- reading the billing ledger (#793) -----------------------------------------------------


def _billing(path: Path) -> Path:
    """One paid turn and, sixty seconds later, one local turn of 2.0 generation-seconds."""
    records = (
        {"shard": {}},
        {
            "kind": "TurnCompleted",
            "produced_at": "2026-09-18T00:00:00+00:00",
            "payload": {"cost_usd": 2.5},
        },
        {
            "kind": "TurnCompleted",
            "produced_at": "2026-09-18T00:01:00+00:00",
            "payload": {
                "model_ms": 900,
                "server_timings": {"prompt_ms": 500.0, "predicted_ms": 1500.0},
            },
        },
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(record) + "\n" for record in records), encoding="utf-8")
    return path


def test_the_estimator_reads_measured_cost_from_the_billing_ledger(tmp_path):
    path = _billing(tmp_path / "billing.jsonl")
    cost = _estimator(billing_ledger=path).estimate("develop").cost
    assert cost == MeasuredCost(2.5, 2.0, 60.0, path, ())


def test_without_a_billing_ledger_nothing_is_read():
    assert _estimator().estimate("develop").cost == MeasuredCost()


def test_a_missing_billing_ledger_is_a_named_problem(tmp_path):
    cost = _estimator(billing_ledger=tmp_path / "absent.jsonl").estimate("develop").cost
    assert (cost.paid_dollars, cost.generation_seconds) == (None, None)
    assert cost.problems[0].startswith("billing ledger unavailable at")


def test_the_command_reads_the_forecasts_billing_ledger(repo, capsys):
    root, _models, runner = repo
    _billing(root / ".vibey" / "billing-ledger.jsonl")
    assert (
        Cli.main(["estimate", "--operation", "develop", "--json"], services=_services(runner)) == 3
    )
    cost = json.loads(capsys.readouterr().out)["cost"]
    assert cost["value"] is None
    assert cost["measured"]["paid_dollars"] == 2.5
    assert cost["measured"]["generation_seconds"] == 2.0
    assert cost["measured"]["ledger"].endswith(".vibey/billing-ledger.jsonl")


def test_the_command_takes_a_billing_ledger_flag(repo, capsys, tmp_path):
    *_, runner = repo
    path = _billing(tmp_path / "elsewhere" / "ledger.jsonl")
    argv = ["estimate", "--operation", "develop", "--json", "--billing-ledger", str(path)]
    assert Cli.main(argv, services=_services(runner)) == 3
    assert json.loads(capsys.readouterr().out)["cost"]["measured"]["ledger"] == str(path)


def test_the_command_says_when_the_billing_ledger_is_absent(repo, capsys):
    *_, runner = repo
    assert Cli.main(["estimate", "--operation", "develop"], services=_services(runner)) == 3
    assert "cost measured: unknown — billing ledger unavailable at" in capsys.readouterr().out
