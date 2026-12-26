# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The local backend's requester: a detached instance per request (#458, ADR-0045 §3 and §11)."""

import asyncio
import dataclasses
import os
import sys
import time
from collections.abc import Mapping
from pathlib import Path
from uuid import uuid4

from tests.fakes import harness_client as client_fake
from tests.fakes import harness_fakes, harness_requests
from vibey.domain.engine.models import answer_status, test_outcome
from vibey.domain.engine.models import test_run_result as result_model
from vibey.domain.engine.services import test_harness_codec, test_run_record_codec
from vibey.infrastructure.engine.services import (
    file_test_run_store,
    local_harness_client,
    machine_lock,
    supervisor_spawner,
    test_harness_settings,
)
from vibey.infrastructure.engine.services.interfaces import (
    harness_client_interface,
    local_harness_client_interface,
    supervisor_spawner_interface,
)

STILL_GOING = "the run is still going; run the same command again to receive its result"


class AnsweringSpawner:
    """Stands in for the supervisor: it takes the request and writes its answer."""

    def __init__(self, store: file_test_run_store.FileTestRunStore, *, answer: bool) -> None:
        self._store = store
        self._answer = answer
        self.calls: list[dict[str, object]] = []

    async def spawn(
        self,
        *,
        request_file: Path,
        config_path: Path | None,
        log_path: Path,
        env: Mapping[str, str],
        cwd: Path,
    ) -> int:
        self.calls.append(
            {
                "request_file": request_file,
                "config_path": config_path,
                "log_path": log_path,
                "env": dict(env),
                "cwd": cwd,
            }
        )
        if self._answer:
            request = self._store.take_request(request_file)
            self._store.put_answer(dataclasses.replace(passed(), request_id=request.request_id))
        return 4242


def passed() -> result_model.TestRunResult:
    return result_model.TestRunResult(
        request_id=uuid4(),
        status=answer_status.AnswerStatus.EXECUTED,
        backend="local",
        run_id=uuid4(),
        key="0" * 64,
        outcome=test_outcome.TestOutcome.PASSED,
        exit_code=0,
        flaky=False,
        flaky_runs=(),
        recorded_at=None,
        tested_tree="wt1:x",
        output_tail="ok",
        gate_reports=(),
        detail="",
        log_path=None,
    )


class Rig:
    def __init__(
        self,
        root: Path,
        *,
        answer: bool = True,
        fast: result_model.TestRunResult | None = None,
        config_path: Path | None = None,
    ) -> None:
        self.cwd = root / "work"
        self.cwd.mkdir()
        self.settings = test_harness_settings.TestHarnessSettings.from_sources(
            None,
            {
                "HOME": str(root),
                "VIBEY_HARNESS_STATE_DIR": str(root / "state"),
                "VIBEY_HARNESS_WAIT_SECONDS": "1",
            },
            hostname="h",
        )
        messages = test_harness_codec.TestHarnessCodec()
        self.store = file_test_run_store.FileTestRunStore(
            self.settings.state_dir,
            messages=messages,
            records=test_run_record_codec.TestRunRecordCodec(messages),
        )
        self.builder = harness_requests.FixedRequestBuilder()
        answers = {} if fast is None else {(str(self.cwd), ("-q",)): fast}
        self.fast_path = harness_requests.ScriptedFastPath(answers)
        self.spawner = AnsweringSpawner(self.store, answer=answer)
        self.lock = machine_lock.MachineLock(self.settings.lock_path)
        self.client = local_harness_client.LocalHarnessClient(
            settings=self.settings,
            store=self.store,
            builder=self.builder,
            fast_path=self.fast_path,
            spawner=self.spawner,
            lock=self.lock,
            environ={"PATH": "/bin"},
            config_path=config_path,
            poll_seconds=0.05,
        )

    async def request(self) -> result_model.TestRunResult:
        return await self.client.request(
            cwd=self.cwd, argv=("-q",), gates=(), fresh=False, environ={}
        )


async def test_request_returns_the_fast_path_answer_without_spawning(tmp_path: Path) -> None:
    rig = Rig(tmp_path, fast=passed())
    result = await rig.request()
    assert result.output_tail == "ok"
    assert result.request_id == rig.builder.built[0].request_id
    assert rig.spawner.calls == []
    assert not rig.settings.state_dir.exists()


async def test_request_spawns_and_returns_the_written_answer(tmp_path: Path) -> None:
    config = tmp_path / "vibey.toml"
    rig = Rig(tmp_path, config_path=config)
    result = await rig.request()
    request = rig.builder.built[0]
    assert result.request_id == request.request_id
    assert result.outcome is test_outcome.TestOutcome.PASSED
    (call,) = rig.spawner.calls
    assert call == {
        "request_file": rig.settings.state_dir / "requests" / f"{request.request_id}.json",
        "config_path": config,
        "log_path": rig.store.supervisor_log_path(request.request_id),
        "env": {"PATH": "/bin"},
        "cwd": rig.settings.state_dir,
    }


async def test_an_answer_written_late_is_picked_up_by_polling(tmp_path: Path) -> None:
    rig = Rig(tmp_path, answer=False)

    async def answer_later() -> None:
        while not rig.spawner.calls:
            await asyncio.sleep(0.01)
        request = rig.builder.built[0]
        rig.store.put_answer(dataclasses.replace(passed(), request_id=request.request_id))

    result, _ = await asyncio.gather(rig.request(), answer_later())
    assert result.status is answer_status.AnswerStatus.EXECUTED


async def test_still_running_after_the_wait_names_the_holder(tmp_path: Path) -> None:
    rig = Rig(tmp_path, answer=False)
    hold = await rig.lock.acquire(timeout_seconds=0, holder={"since": "2026-01-01T00:00:00+00:00"})
    assert hold is not None
    try:
        started = time.monotonic()
        result = await rig.request()
    finally:
        hold.release()
    assert time.monotonic() - started >= 1
    assert result.status is answer_status.AnswerStatus.STILL_RUNNING
    assert result.backend == "local"
    assert result.request_id == rig.builder.built[0].request_id
    assert result.outcome is None and result.run_id is None and result.output_tail == ""
    assert result.detail == (
        f"{STILL_GOING} (the machine's test lock is held by pid {os.getpid()} "
        "since 2026-01-01T00:00:00+00:00)"
    )


async def test_still_running_without_a_holder(tmp_path: Path) -> None:
    result = await Rig(tmp_path, answer=False).request()
    assert result.status is answer_status.AnswerStatus.STILL_RUNNING
    assert result.detail == STILL_GOING


async def wait_for_file(path: Path) -> str:
    deadline = time.monotonic() + 3
    while not (path.exists() and path.stat().st_size):
        assert time.monotonic() < deadline, f"{path} never appeared"
        await asyncio.sleep(0.02)
    return path.read_text()


async def spawn(
    tmp_path: Path, code: str, *, request_file: Path, config_path: Path | None = None
) -> int:
    spawner = supervisor_spawner.SupervisorSpawner(argv_prefix=(sys.executable, "-c", code))
    return await spawner.spawn(
        request_file=request_file,
        config_path=config_path,
        log_path=tmp_path / "supervisor.log",
        env={"PATH": os.environ.get("PATH", "")},
        cwd=tmp_path,
    )


async def test_spawner_detaches(tmp_path: Path) -> None:
    code = (
        "import os,pathlib,sys; print('hello'); "
        "pathlib.Path(sys.argv[1] + '.seen').write_text(str(os.getsid(0)))"
    )
    pid = await spawn(tmp_path, code, request_file=tmp_path / "request.json")
    session = await wait_for_file(tmp_path / "request.json.seen")
    assert int(session) == pid != os.getsid(0)
    assert await wait_for_file(tmp_path / "supervisor.log") == "hello\n"
    assert (tmp_path / "supervisor.log").stat().st_mode & 0o777 == 0o600


async def test_spawner_adds_config(tmp_path: Path) -> None:
    code = "import pathlib,sys; pathlib.Path(sys.argv[1] + '.argv').write_text(repr(sys.argv[1:]))"
    request_file = tmp_path / "request.json"
    config = tmp_path / "vibey.toml"
    await spawn(tmp_path, code, request_file=request_file, config_path=config)
    seen = await wait_for_file(tmp_path / "request.json.argv")
    assert seen == repr([str(request_file), "--config", str(config)])


async def test_spawner_makes_relative_paths_absolute(tmp_path: Path) -> None:
    """The supervisor starts in the state directory, so a relative path would be lost."""
    code = "import pathlib,sys; pathlib.Path(sys.argv[1] + '.argv').write_text(repr(sys.argv[1:]))"
    relative = Path(os.path.relpath(tmp_path / "request.json"))
    config = Path(os.path.relpath(tmp_path / "vibey.toml"))
    await spawn(tmp_path, code, request_file=relative, config_path=config)
    seen = await wait_for_file(tmp_path / "request.json.argv")
    assert seen == repr([str(relative.absolute()), "--config", str(config.absolute())])


async def test_scripted_client_records_and_answers(tmp_path: Path) -> None:
    scripted = passed()
    client = client_fake.ScriptedHarnessClient((scripted,))
    first = await client.request(
        cwd=tmp_path, argv=["-q"], gates=[], fresh=True, environ={"A": "1"}
    )
    assert first == dataclasses.replace(scripted, request_id=first.request_id)
    assert first.request_id != scripted.request_id
    assert client.requests == [
        {
            "cwd": tmp_path,
            "argv": ("-q",),
            "gates": (),
            "fresh": True,
            "grant": False,
            "environ": {"A": "1"},
        }
    ]
    request = await harness_requests.FixedRequestBuilder().build(
        cwd=tmp_path, argv=(), gates=(), fresh=False, grant=False, environ={}
    )
    second = await client.submit(request)
    assert client.submitted == [request]
    assert second.request_id == request.request_id
    assert second.backend == "memory"
    assert second.outcome is test_outcome.TestOutcome.PASSED
    client.fail_next = RuntimeError("cue")
    try:
        await client.submit(request)
    except RuntimeError as exc:
        assert str(exc) == "cue"
    else:
        raise AssertionError("the cued failure was not raised")
    assert client.fail_next is None


def test_classes_satisfy_their_interfaces(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    assert isinstance(rig.client, harness_client_interface.HarnessClientInterface)
    assert isinstance(rig.client, local_harness_client_interface.LocalHarnessClientInterface)
    assert isinstance(
        supervisor_spawner.SupervisorSpawner(argv_prefix=("x",)),
        supervisor_spawner_interface.SupervisorSpawnerInterface,
    )
    assert isinstance(
        client_fake.ScriptedHarnessClient(), harness_client_interface.HarnessClientInterface
    )


class MemoryRig:
    """The same client over the registered fakes: no file, flock or child process."""

    def __init__(self, *, answer: bool = True, fast: result_model.TestRunResult | None = None):
        self.cwd = Path("/work")
        self.settings = dataclasses.replace(
            test_harness_settings.TestHarnessSettings.from_sources(
                None,
                {"HOME": "/memory", "VIBEY_HARNESS_STATE_DIR": "/memory/state"},
                hostname="h",
            ),
            wait_seconds=0,
        )
        self.store = harness_fakes.InMemoryTestRunStore()
        self.builder = harness_requests.FixedRequestBuilder()
        answers = {} if fast is None else {(str(self.cwd), ("-q",)): fast}
        self.spawner = harness_fakes.RecordingSupervisorSpawner(
            on_spawn=self._answer if answer else None
        )
        self.lock = harness_fakes.InMemoryMachineLock()
        self.client = local_harness_client.LocalHarnessClient(
            settings=self.settings,
            store=self.store,
            builder=self.builder,
            fast_path=harness_requests.ScriptedFastPath(answers),
            spawner=self.spawner,
            lock=self.lock,
            environ={"PATH": "/bin"},
        )

    def _answer(self, request_file: Path) -> None:
        request = self.store.take_request(request_file)
        self.store.put_answer(dataclasses.replace(passed(), request_id=request.request_id))

    async def request(self) -> result_model.TestRunResult:
        return await self.client.request(
            cwd=self.cwd, argv=("-q",), gates=(), fresh=False, environ={}
        )


async def test_memory_fast_path_answer_spawns_nothing() -> None:
    rig = MemoryRig(fast=passed())
    assert (await rig.request()).output_tail == "ok"
    assert rig.spawner.calls == []


async def test_memory_request_spawns_once_and_returns_the_answer() -> None:
    rig = MemoryRig()
    result = await rig.request()
    request = rig.builder.built[0]
    assert result.request_id == request.request_id
    (call,) = rig.spawner.calls
    assert call.env == {"PATH": "/bin"}
    assert call.cwd == rig.settings.state_dir
    assert call.log_path == rig.store.supervisor_log_path(request.request_id)


async def test_memory_still_running_names_the_holder() -> None:
    rig = MemoryRig(answer=False)
    rig.lock.seize({"pid": 7, "since": "then"})
    result = await rig.request()
    assert result.status is answer_status.AnswerStatus.STILL_RUNNING
    assert result.detail == f"{STILL_GOING} (the machine's test lock is held by pid 7 since then)"


async def test_memory_still_running_without_a_holder() -> None:
    assert (await MemoryRig(answer=False).request()).detail == STILL_GOING
