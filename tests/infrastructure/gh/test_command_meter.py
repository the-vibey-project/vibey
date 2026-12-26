# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Delivery commands record their duration and outcome (vibey#649)."""

import io
from collections.abc import Mapping
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest

from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.services.measurement_codec import MeasurementCodec
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.repositories.measurement_log import MeasurementLog
from vibey.infrastructure.gh.services.command_meter import CommandMeter
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.interfaces.command_meter_interface import (
    CommandMeterInterface,
)

NOW = datetime(2026, 12, 26, 12, 0, tzinfo=UTC)


class ListLog:
    """A measurement log that keeps what it is given, or refuses with `failure`."""

    def __init__(self, failure: Exception | None = None) -> None:
        self.payloads: list[Mapping[str, object]] = []
        self.failure = failure

    def append(self, payload: Mapping[str, object], path: Path) -> int:
        if self.failure is not None:
            raise self.failure
        self.payloads.append(payload)
        return len(self.payloads)

    def read(self, path: Path) -> tuple[Mapping[str, object], ...]:
        return tuple(self.payloads)


def _meter(log: ListLog, stderr: io.StringIO | None = None) -> CommandMeter:
    ticks = iter((0.0, 2.5))
    return CommandMeter(
        path=Path("unused.jsonl"),
        log=log,
        now=lambda: NOW,
        monotonic=lambda: next(ticks),
        ids=lambda: "6f1c2a0e-0000-4000-8000-000000000649",
        instance="host",
        stderr=stderr or io.StringIO(),
    )


def test_a_successful_command_is_measured_ok() -> None:
    log = ListLog()

    assert _meter(log).run("merge-train", None, lambda: 0) == 0

    (payload,) = log.payloads
    decoded = MeasurementCodec().decode(payload)
    assert decoded.subject.name == "vibey-gh.merge-train"
    assert decoded.outcome is MeasuredOutcome.OK
    assert payload["readings"] == {"latency_seconds": 2.5}
    assert (decoded.detail, decoded.instance, decoded.causation_id) == ("exit 0", "host", None)


def test_a_nonzero_exit_is_measured_failed_with_its_action() -> None:
    log = ListLog()

    assert _meter(log).run("pr-automation", "evaluate", lambda: 1) == 1

    decoded = MeasurementCodec().decode(log.payloads[0])
    assert decoded.subject.name == "vibey-gh.pr-automation.evaluate"
    assert (decoded.outcome, decoded.detail) == (MeasuredOutcome.FAILED, "exit 1")


@pytest.mark.parametrize(
    ("raised", "outcome", "detail"),
    [
        (RuntimeError("x" * 600), "failed", ("RuntimeError: " + "x" * 600)[:500]),
        (KeyboardInterrupt(), "cancelled", "interrupted"),
        (SystemExit(0), "ok", "exit 0"),
        (SystemExit(None), "ok", "exit None"),
        (SystemExit(2), "failed", "exit 2"),
        (SystemExit("boom"), "failed", "exit boom"),
    ],
)
def test_exceptions_interrupts_and_exits_are_measured_and_reraised(
    raised: BaseException, outcome: str, detail: str
) -> None:
    log = ListLog()

    def call() -> int:
        raise raised

    with pytest.raises(type(raised)) as seen:
        _meter(log).run("promote", None, call)

    assert seen.value is raised
    (payload,) = log.payloads
    assert (payload["outcome"], payload["detail"]) == (outcome, detail)


@pytest.mark.parametrize("failure", [OSError("read-only"), ValueError("read-only")])
def test_a_log_failure_is_reported_and_never_changes_the_result(failure: Exception) -> None:
    stderr = io.StringIO()

    assert _meter(ListLog(failure), stderr).run("promote", None, lambda: 3) == 3

    assert stderr.getvalue() == "vibey-gh: measurement not recorded: read-only\n"


def test_the_log_path_comes_from_config_then_environment(tmp_path: Path) -> None:
    (tmp_path / ".vibey-gh.toml").write_text('[measure]\nlog = "m.jsonl"\n')
    cfg = InfrastructureGhConfig.load_config(tmp_path)
    assert cfg.measurement_log == "m.jsonl"

    configured = CommandMeter.for_repository(cfg, {}, root=tmp_path)
    overridden = CommandMeter.for_repository(
        cfg, {"VIBEY_MEASURE_LOG": str(tmp_path / "env.jsonl")}, root=tmp_path
    )

    assert configured.path == tmp_path / "m.jsonl"
    assert overridden.path == tmp_path / "env.jsonl"


def test_the_default_log_is_under_vibey_and_an_empty_one_is_refused(tmp_path: Path) -> None:
    (tmp_path / ".vibey-gh.toml").write_text("")
    cfg = InfrastructureGhConfig.load_config(tmp_path)

    assert cfg.measurement_log == ".vibey/measurements.jsonl"
    for empty in ("", "  "):
        with pytest.raises(ValueError, match="measure.log must be a non-empty path"):
            replace(cfg, measurement_log=empty)


def test_the_meter_writes_what_the_log_reads(tmp_path: Path) -> None:
    path = tmp_path / "m.jsonl"

    CommandMeter(path=path).run("local-review", None, lambda: 0)

    (record,) = MeasurementLog().read(path)
    payload = record["payload"]
    assert isinstance(payload, dict)
    assert MeasurementCodec().decode(payload).subject.name == "vibey-gh.local-review"


def test_the_meter_satisfies_its_interface(tmp_path: Path) -> None:
    assert isinstance(CommandMeter(path=tmp_path / "m.jsonl"), CommandMeterInterface)
    assert GhConfig.measurement_log == ".vibey/measurements.jsonl"
