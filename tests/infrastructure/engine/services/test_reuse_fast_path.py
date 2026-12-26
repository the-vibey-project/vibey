# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Build a request, and answer a repeat without spawning anything (#457, 8.e)."""

import dataclasses
from datetime import timedelta
from pathlib import Path
from uuid import uuid4

import pytest

from tests.fakes import harness_environment, harness_requests, system
from tests.fakes import harness_instance as instance_fake
from vibey.domain.engine.models import answer_status, recorded_attempt, test_outcome
from vibey.domain.engine.services import (
    coverage_gate,
    test_harness_codec,
    test_reuse_policy,
    test_run_key,
    test_run_record_codec,
)
from vibey.domain.engine.services import test_run_record as record_model
from vibey.infrastructure.engine.services import environment_probe, file_test_run_store
from vibey.infrastructure.engine.services import reuse_fast_path as fp
from vibey.infrastructure.engine.services import test_harness_request_builder as rb
from vibey.infrastructure.engine.services import test_harness_settings as settings_module
from vibey.infrastructure.engine.services.interfaces import (
    reuse_fast_path_interface,
    test_harness_request_builder_interface,
)

Outcome = test_outcome.TestOutcome
Status = answer_status.AnswerStatus


class Digest:
    async def digest(self, cwd: Path) -> str:
        return "wt1:fixed"


def _builder(tmp_path: Path) -> rb.TestHarnessRequestBuilder:
    settings = settings_module.TestHarnessSettings.from_sources(
        None, {"HOME": str(tmp_path)}, hostname="test"
    )
    return rb.TestHarnessRequestBuilder(
        settings=settings,
        probe=environment_probe.EnvironmentProbe(
            pass_env=settings.pass_env,
            database_env="",
            versions=harness_environment.ScriptedDatabaseVersionReader(),
            distributions=lambda: [],
        ),
        clock=system.FakeClock(),
        requester="tester",
    )


class Rig:
    def __init__(self, tmp_path: Path) -> None:
        self.state = tmp_path / "state"
        messages = test_harness_codec.TestHarnessCodec()
        self.store = file_test_run_store.FileTestRunStore(
            self.state,
            messages=messages,
            records=test_run_record_codec.TestRunRecordCodec(messages),
        )
        self.store.ensure()
        self.clock = system.FakeClock()
        self.path = fp.ReuseFastPath(
            store=self.store,
            digest=Digest(),
            reuse=test_reuse_policy.TestReusePolicy(timedelta(hours=1), timedelta(hours=1)),
            clock=self.clock,
            backend="local",
        )

    async def request(
        self,
        *,
        argv: tuple[str, ...] = (),
        fresh: bool = False,
        grant: bool = False,
    ) -> object:
        return await harness_requests.FixedRequestBuilder().build(
            cwd=self.state, argv=argv, gates=(), fresh=fresh, grant=grant, environ={}
        )

    def record(self, request: object, outcome: test_outcome.TestOutcome) -> object:
        key = test_run_key.TestRunKey.derive(
            "wt1:fixed",
            request.selection,  # type: ignore[attr-defined]
            request.environment,  # type: ignore[attr-defined]
        )
        record = self.store.begin(
            record_model.TestRunRecord(
                run_id=uuid4(),
                request_id=uuid4(),
                key=key,
                attempt=0,
                cwd=str(self.state),
                selection=request.selection,  # type: ignore[attr-defined]
                environment=request.environment,  # type: ignore[attr-defined]
                requester="t",
                instance="i",
                pid=1,
                delivery_count=0,
                started_at=self.clock.now(),
                tree_before="wt1:fixed",
                load_before=None,
                log_path="/l",
            )
        )
        finished = record.finish(
            outcome=outcome,
            exit_code=0 if outcome is Outcome.PASSED else 3,
            timed_out=False,
            tree_after="wt1:fixed",
            finished_at=self.clock.now(),
            duration_seconds=1.0,
            load_after=None,
            output_tail="tail",
            gate_reports=(),
            detail="",
            coverage_data=None,
        )
        self.store.finish(finished)
        return finished

    def listing(self) -> list[tuple[str, bytes]]:
        return sorted((str(p), p.read_bytes()) for p in self.state.rglob("*") if p.is_file())


async def test_builder_fills_every_field(tmp_path: Path) -> None:
    gate = coverage_gate.CoverageGate("src/*", 100)
    request = await _builder(tmp_path).build(
        cwd=tmp_path / "a" / "..",
        argv=["-q"],
        gates=[gate],
        fresh=True,
        grant=True,
        environ={"VIBEY_TEST_X": "1", "OTHER": "2"},
    )
    assert request.cwd == str(tmp_path.resolve())
    assert request.selection.command == ("uv", "run", "--no-sync", "pytest")
    assert (request.selection.argv, request.selection.gates) == (("-q",), (gate,))
    assert request.env == (("VIBEY_TEST_X", "1"),)
    assert request.environment.database == "unset"
    assert (request.fresh, request.grant, request.requester) == (True, True, "tester")
    assert request.requested_at == system.FakeClock().now()
    assert request.start_by - request.requested_at == timedelta(seconds=3600)


async def test_fast_path_reuses_without_writing(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    request = await rig.request()
    record = rig.record(request, Outcome.PASSED)
    before = rig.listing()
    result = await rig.path.answer(request)
    assert result is not None
    assert (result.status, result.outcome, result.output_tail, result.backend) == (
        Status.REUSED,
        Outcome.PASSED,
        "tail",
        "local",
    )
    assert result.run_id == record.run_id  # type: ignore[attr-defined]
    assert result.request_id == request.request_id  # type: ignore[attr-defined]
    assert result.tested_tree == "wt1:fixed"
    assert rig.listing() == before


async def test_fast_path_reports_parked_without_writing(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    request = await rig.request()
    rig.record(request, Outcome.CRASHED)
    before = rig.listing()
    result = await rig.path.answer(request)
    assert result is not None
    assert (result.status, result.outcome, result.exit_code) == (Status.PARKED, Outcome.CRASHED, 3)
    assert "requeue" in result.detail
    assert rig.listing() == before


@pytest.mark.parametrize("change", [{"fresh": True}, {"grant": True}, {"argv": ("--cov",)}])
async def test_fast_path_leaves_these_to_the_instance(
    tmp_path: Path, change: dict[str, object]
) -> None:
    rig = Rig(tmp_path)
    request = await rig.request(**change)  # type: ignore[arg-type]
    rig.record(request, Outcome.PASSED)
    assert await rig.path.answer(request) is None


async def test_fast_path_has_nothing_for_an_unrecorded_input(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    assert await rig.path.answer(await rig.request()) is None


class Forgetful:
    """A store that lists an attempt as recorded and then cannot produce it."""

    def __init__(self, store: file_test_run_store.FileTestRunStore) -> None:
        self._store = store

    def attempts_as_recorded(self, key: str) -> tuple[recorded_attempt.RecordedAttempt, ...]:
        return self._store.attempts_as_recorded(key)

    def attempts(self, key: str) -> tuple[record_model.TestRunRecord, ...]:
        return ()


async def test_fast_path_leaves_an_attempt_it_cannot_find(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    request = await rig.request()
    rig.record(request, Outcome.PASSED)
    path = fp.ReuseFastPath(
        store=Forgetful(rig.store),  # type: ignore[arg-type]
        digest=Digest(),
        reuse=test_reuse_policy.TestReusePolicy(timedelta(hours=1), timedelta(hours=1)),
        clock=rig.clock,
        backend="local",
    )
    assert await path.answer(request) is None  # type: ignore[arg-type]


async def test_scripted_fast_path_follows_the_real_rule(tmp_path: Path) -> None:
    builder = harness_requests.FixedRequestBuilder()
    request = await builder.build(
        cwd=tmp_path, argv=("-q",), gates=(), fresh=False, grant=False, environ={}
    )
    answer = await instance_fake.ScriptedHarnessInstance().handle(request)
    scripted = harness_requests.ScriptedFastPath({(str(tmp_path), ("-q",)): answer})
    again = dataclasses.replace(request, request_id=uuid4())
    found = await scripted.answer(again)
    assert found is not None and found.request_id == again.request_id
    assert await scripted.answer(dataclasses.replace(request, fresh=True)) is None
    assert await harness_requests.ScriptedFastPath().answer(request) is None
    assert scripted.asked[0] == again
    assert builder.built == [request]


def test_classes_satisfy_their_interfaces(tmp_path: Path) -> None:
    for builder in (_builder(tmp_path), harness_requests.FixedRequestBuilder()):
        assert isinstance(
            builder, test_harness_request_builder_interface.TestHarnessRequestBuilderInterface
        )
    for path in (Rig(tmp_path).path, harness_requests.ScriptedFastPath()):
        assert isinstance(path, reuse_fast_path_interface.ReuseFastPathInterface)
