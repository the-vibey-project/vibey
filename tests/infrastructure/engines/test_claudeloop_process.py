# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import asyncio
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

import pytest

from vibey.application.engine.contracts.run_spec import RunSpec
from vibey.application.engine.models.capacity_deferred import CapacityDeferred
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.isolation_level import IsolationLevel
from vibey.infrastructure.engine.models.command_result import CommandResult
from vibey.infrastructure.engine.services.async_subprocess_executor import AsyncSubprocessExecutor
from vibey.infrastructure.engine.services.claude_loop_process import ClaudeLoopProcess
from vibey.infrastructure.engine.services.claudeloop_process import ClaudeloopProcess


class FakeExecutor:
    def __init__(self, result: CommandResult) -> None:
        self.result = result
        self.calls: list[tuple[str, ...]] = []

    async def execute(self, argv: tuple[str, ...]) -> CommandResult:
        self.calls.append(argv)
        return self.result


class FakeLocator:
    """Finds programs where it is told to, whatever this machine has installed."""

    def __init__(self, found: str | None = None) -> None:
        self.found = found

    def which(self, name: str) -> str | None:
        return self.found


_PRINT_ENV = "import json, os; print(json.dumps(dict(os.environ)))"


def _program(tmp_path: Path, name: str, body: str) -> str:
    """A real executable for a test to run: hermetic, and nothing is patched."""
    path = tmp_path / name
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(0o755)
    return str(path)


def spec(tmp_path: Path) -> RunSpec:
    return RunSpec(
        run_id=UUID("00000000-0000-0000-0000-000000000123"),
        worktree_path=tmp_path,
        prompt="# Bounded DESIGN research\n",
        effort=Effort.STANDARD,
        isolation=IsolationLevel.WORKTREE,
    )


async def test_cancelling_executor_terminates_and_reaps_its_child(tmp_path: Path) -> None:
    pid_file = tmp_path / "pid"
    # More than the pipe and the stream buffer hold, so the pid is written only once
    # `execute` is reading. A cancel before that is asyncio's to clean up, not ours.
    body = f"head -c 1048576 /dev/zero; echo $$ > '{pid_file}'; exec sleep 30"
    program = _program(tmp_path, "claudeloop", body)
    running = asyncio.create_task(AsyncSubprocessExecutor().execute((program, "run")))
    while not (pid_file.exists() and pid_file.read_text().strip()):
        await asyncio.sleep(0.01)

    running.cancel()
    with pytest.raises(asyncio.CancelledError):
        await running

    with pytest.raises(ProcessLookupError):  # terminated and reaped
        os.kill(int(pid_file.read_text()), 0)


async def test_run_materializes_plan_enforces_caps_and_reads_latest_response(
    tmp_path: Path,
) -> None:
    run_id = "20260814T120000Z-abcd1234"
    events = tmp_path / ".claudeloop" / "runs" / run_id / "events.jsonl"
    events.parent.mkdir(parents=True)
    events.write_text(
        "not-json\n"
        + json.dumps({"event_type": "chatter.assistant", "payload": {"text": "first"}})
        + "\n"
        + json.dumps({"event_type": "chatter.assistant", "payload": {"text": "final"}})
        + "\n"
    )
    executor = FakeExecutor(CommandResult(0, "", f"Run id: {run_id}\nTrace id: trace-1\n"))
    process = ClaudeLoopProcess(
        executor=executor, max_turns=1, max_dollars=0.25, locator=FakeLocator()
    )

    result = await process.run(spec(tmp_path), web_search=True)

    plan = tmp_path / ".vibey" / "plans" / "00000000-0000-0000-0000-000000000123.md"
    assert plan.read_text() == "# Bounded DESIGN research\n"
    assert executor.calls == [
        (
            "claudeloop",
            "run",
            str(plan),
            "--run-id",
            "00000000-0000-0000-0000-000000000123",
            "--strict-mcp",
            "--confine-writes",
            "--preset",
            "medium",
            "--effort",
            "high",
            "--cwd",
            str(tmp_path),
            "--max-turns",
            "1",
            "--max-dollars",
            "0.25",
            "--no-auto-model",
            "--no-save-points",
            "--max-wait",
            "1",
            "--web-search",
        )
    ]
    assert result.run_id == run_id
    assert result.response == "final"
    assert result.run_dir == events.parent


async def test_result_message_is_a_fallback_when_chatter_is_absent(tmp_path: Path) -> None:
    run_id = "20260814T120000Z-abcd1234"
    events = tmp_path / ".claudeloop" / "runs" / run_id / "events.jsonl"
    events.parent.mkdir(parents=True)
    events.write_text(
        json.dumps(
            {
                "event_type": "sdk.message",
                "payload": {"type": "ResultMessage", "result": "fallback"},
            }
        )
    )
    process = ClaudeLoopProcess(
        executor=FakeExecutor(CommandResult(0, "", f"Run id: {run_id}\n")),
        max_turns=1,
        max_dollars=0.1,
    )
    assert (await process.run(spec(tmp_path))).response == "fallback"


async def test_valid_structured_chatter_survives_turn_exhaustion_exit(tmp_path: Path) -> None:
    run_id = "20260814T120000Z-abcd1234"
    events = tmp_path / ".claudeloop" / "runs" / run_id / "events.jsonl"
    events.parent.mkdir(parents=True)
    response = '```json\n{"questions": []}\n```'
    events.write_text(
        json.dumps({"event_type": "chatter.assistant", "payload": {"text": response}})
    )
    process = ClaudeLoopProcess(
        executor=FakeExecutor(
            CommandResult(1, "", f"Run id: {run_id}\nReached maximum number of turns (1)")
        ),
        max_turns=1,
        max_dollars=0.25,
    )

    result = await process.run(spec(tmp_path))

    assert result.response == response
    assert result.run_dir == events.parent


async def test_identical_prompt_reuses_completed_run_without_another_paid_call(
    tmp_path: Path,
) -> None:
    previous_plan = tmp_path / ".vibey" / "plans" / "previous.md"
    previous_plan.parent.mkdir(parents=True)
    previous_plan.write_text("# Bounded DESIGN research\n")
    run_dir = tmp_path / ".claudeloop" / "runs" / "20260814T120000Z-abcd1234"
    run_dir.mkdir(parents=True)
    (run_dir / "meta.json").write_text(json.dumps({"plan_path": str(previous_plan)}))
    (run_dir / "events.jsonl").write_text(
        json.dumps({"event_type": "chatter.assistant", "payload": {"text": '{"recovered":true}'}})
    )
    executor = FakeExecutor(CommandResult(0, "", "should not run"))
    process = ClaudeLoopProcess(executor=executor, max_turns=1, max_dollars=0.1)

    result = await process.run(spec(tmp_path))

    assert result.response == '{"recovered":true}'
    assert result.run_dir == run_dir
    assert executor.calls == []


async def test_identical_prompt_reuses_fenced_json_after_leading_prose(tmp_path: Path) -> None:
    previous_plan = tmp_path / ".vibey" / "plans" / "previous.md"
    previous_plan.parent.mkdir(parents=True)
    previous_plan.write_text("# Bounded DESIGN research\n")
    run_dir = tmp_path / ".claudeloop" / "runs" / "20260814T120000Z-abcd1234"
    run_dir.mkdir(parents=True)
    (run_dir / "meta.json").write_text(json.dumps({"plan_path": str(previous_plan)}))
    response = 'Research result:\n```json\n{"recovered":true}\n```'
    (run_dir / "events.jsonl").write_text(
        json.dumps({"event_type": "chatter.assistant", "payload": {"text": response}})
    )
    executor = FakeExecutor(CommandResult(0, "", "should not run"))
    process = ClaudeLoopProcess(executor=executor, max_turns=1, max_dollars=0.1)

    assert (await process.run(spec(tmp_path))).response == response
    assert executor.calls == []


async def test_unstructured_incomplete_response_is_not_reused(tmp_path: Path) -> None:
    previous_plan = tmp_path / ".vibey" / "plans" / "previous.md"
    previous_plan.parent.mkdir(parents=True)
    previous_plan.write_text("# Bounded DESIGN research\n")
    old_run = tmp_path / ".claudeloop" / "runs" / "20260814T120000Z-abcd1234"
    old_run.mkdir(parents=True)
    (old_run / "meta.json").write_text(json.dumps({"plan_path": str(previous_plan)}))
    (old_run / "events.jsonl").write_text(
        json.dumps({"event_type": "chatter.assistant", "payload": {"text": "I'll examine this."}})
    )
    new_run = tmp_path / ".claudeloop" / "runs" / "20260814T130000Z-abcd1234"
    new_run.mkdir()
    (new_run / "events.jsonl").write_text(
        json.dumps({"event_type": "chatter.assistant", "payload": {"text": "{}"}})
    )
    executor = FakeExecutor(CommandResult(0, "", "Run id: 20260814T130000Z-abcd1234\n"))
    process = ClaudeLoopProcess(executor=executor, max_turns=1, max_dollars=0.1)

    assert (await process.run(spec(tmp_path))).response == "{}"
    assert len(executor.calls) == 1


async def test_rate_limit_event_becomes_reset_aware_capacity_defer(tmp_path: Path) -> None:
    run_id = "20260814T130000Z-abcd1234"
    run_dir = tmp_path / ".claudeloop" / "runs" / run_id
    run_dir.mkdir(parents=True)
    (run_dir / "events.jsonl").write_text(
        json.dumps(
            {
                "event_type": "sdk.message",
                "payload": {
                    "type": "RateLimitEvent",
                    "status": "rejected",
                    "rate_limit_type": "five_hour",
                    "resets_at": 1786738200,
                },
            }
        )
    )
    process = ClaudeLoopProcess(
        executor=FakeExecutor(CommandResult(1, "", f"Run id: {run_id}\nnoisy stderr")),
        max_turns=1,
        max_dollars=0.1,
    )

    with pytest.raises(CapacityDeferred) as raised:
        await process.run(spec(tmp_path))

    assert raised.value.retry_at == datetime(2026, 8, 14, 20, 10, tzinfo=UTC)
    assert raised.value.detail == (
        "claudeloop five_hour capacity exhausted until 2026-08-14T20:10:00+00:00"
    )


@pytest.mark.parametrize(
    ("result", "message"),
    [
        (CommandResult(2, "", "bad plan"), "bad plan"),
        (CommandResult(0, "", "no identifier"), "did not report a run id"),
    ],
)
async def test_run_rejects_failed_or_unidentifiable_processes(
    tmp_path: Path, result: CommandResult, message: str
) -> None:
    process = ClaudeLoopProcess(executor=FakeExecutor(result), max_turns=1, max_dollars=0.1)
    with pytest.raises(RuntimeError, match=message):
        await process.run(spec(tmp_path))


@pytest.mark.parametrize(("turns", "dollars"), [(0, 0.1), (1, 0.0), (1, 10.01)])
def test_constructor_rejects_missing_or_excessive_safety_caps(turns: int, dollars: float) -> None:
    with pytest.raises(ValueError, match="cap"):
        ClaudeLoopProcess(
            executor=FakeExecutor(CommandResult(0, "", "")),
            max_turns=turns,
            max_dollars=dollars,
        )


# --- AsyncSubprocessExecutor normal path ------------------------------------


async def test_async_subprocess_executor_normal_path() -> None:
    script = "import sys; print('output'); print('err', file=sys.stderr)"
    result = await AsyncSubprocessExecutor().execute((sys.executable, "-c", script))
    assert result.returncode == 0
    assert result.stdout == "output\n"
    assert result.stderr == "err\n"


# --- _capacity_deferred edge cases ------------------------------------------


async def test_capacity_deferred_returns_none_without_run_id(tmp_path: Path) -> None:
    process = ClaudeLoopProcess(
        executor=FakeExecutor(CommandResult(1, "", "no run id here\n")),
        max_turns=1,
        max_dollars=0.1,
    )
    with pytest.raises(RuntimeError, match="no run id here"):
        await process.run(spec(tmp_path))


async def test_capacity_deferred_returns_none_when_events_file_missing(tmp_path: Path) -> None:
    run_id = "20260814T120000Z-abcd1234"
    process = ClaudeLoopProcess(
        executor=FakeExecutor(CommandResult(1, "", f"Run id: {run_id}\nfailed")),
        max_turns=1,
        max_dollars=0.1,
    )
    with pytest.raises(RuntimeError, match="failed"):
        await process.run(spec(tmp_path))


async def test_capacity_deferred_skips_non_rate_limit_events(tmp_path: Path) -> None:
    run_id = "20260814T120000Z-abcd1234"
    run_dir = tmp_path / ".claudeloop" / "runs" / run_id
    run_dir.mkdir(parents=True)
    (run_dir / "events.jsonl").write_text(
        json.dumps({"event_type": "sdk.message", "payload": {"type": "Other"}})
        + "\n"
        + "not-json-line\n"
    )
    process = ClaudeLoopProcess(
        executor=FakeExecutor(CommandResult(1, "", f"Run id: {run_id}\nerror")),
        max_turns=1,
        max_dollars=0.1,
    )
    with pytest.raises(RuntimeError, match="error"):
        await process.run(spec(tmp_path))


async def test_capacity_deferred_skips_non_rejected_rate_limit(tmp_path: Path) -> None:
    run_id = "20260814T120000Z-abcd1234"
    run_dir = tmp_path / ".claudeloop" / "runs" / run_id
    run_dir.mkdir(parents=True)
    (run_dir / "events.jsonl").write_text(
        json.dumps(
            {
                "event_type": "sdk.message",
                "payload": {
                    "type": "RateLimitEvent",
                    "status": "accepted",
                    "resets_at": 1786738200,
                },
            }
        )
    )
    process = ClaudeLoopProcess(
        executor=FakeExecutor(CommandResult(1, "", f"Run id: {run_id}\nerror")),
        max_turns=1,
        max_dollars=0.1,
    )
    with pytest.raises(RuntimeError, match="error"):
        await process.run(spec(tmp_path))


# --- _last_response edge cases -----------------------------------------------


async def test_last_response_returns_empty_when_events_file_missing(tmp_path: Path) -> None:
    from vibey.infrastructure.engine.services.claudeloop_process import ClaudeloopProcess
    from vibey.infrastructure.engine.services.plain_files import PlainFiles

    assert ClaudeloopProcess._last_response(tmp_path / "nonexistent.jsonl", PlainFiles()) == ""


async def test_last_response_skips_non_dict_payloads(tmp_path: Path) -> None:
    from vibey.infrastructure.engine.services.claudeloop_process import ClaudeloopProcess
    from vibey.infrastructure.engine.services.plain_files import PlainFiles

    events_file = tmp_path / "events.jsonl"
    events_file.write_text(
        json.dumps({"event_type": "chatter.assistant", "payload": "string-not-dict"}) + "\n"
    )
    assert ClaudeloopProcess._last_response(events_file, PlainFiles()) == ""


async def test_last_response_returns_result_message(tmp_path: Path) -> None:
    from vibey.infrastructure.engine.services.claudeloop_process import ClaudeloopProcess
    from vibey.infrastructure.engine.services.plain_files import PlainFiles

    events_file = tmp_path / "events.jsonl"
    events_file.write_text(
        json.dumps(
            {
                "event_type": "sdk.message",
                "payload": {"type": "ResultMessage", "result": "answer"},
            }
        )
    )
    assert ClaudeloopProcess._last_response(events_file, PlainFiles()) == "answer"


# --- _find_reusable_result edge cases ----------------------------------------


async def test_find_reusable_skips_non_dir_entries(tmp_path: Path) -> None:
    runs_root = tmp_path / ".claudeloop" / "runs"
    runs_root.mkdir(parents=True)
    (runs_root / "not-a-dir.txt").write_text("file not dir")
    executor = FakeExecutor(CommandResult(0, "", "Run id: new-run\n"))
    process = ClaudeLoopProcess(executor=executor, max_turns=1, max_dollars=0.1)
    new_run = tmp_path / ".claudeloop" / "runs" / "new-run"
    new_run.mkdir()
    (new_run / "events.jsonl").write_text(
        json.dumps({"event_type": "chatter.assistant", "payload": {"text": "{}"}})
    )
    await process.run(spec(tmp_path))
    assert len(executor.calls) == 1


async def test_find_reusable_skips_invalid_run_id_names(tmp_path: Path) -> None:
    runs_root = tmp_path / ".claudeloop" / "runs"
    runs_root.mkdir(parents=True)
    (runs_root / "!!!invalid").mkdir()
    executor = FakeExecutor(CommandResult(0, "", "Run id: new-run\n"))
    process = ClaudeLoopProcess(executor=executor, max_turns=1, max_dollars=0.1)
    new_run = runs_root / "new-run"
    new_run.mkdir()
    (new_run / "events.jsonl").write_text(
        json.dumps({"event_type": "chatter.assistant", "payload": {"text": "{}"}})
    )
    await process.run(spec(tmp_path))
    assert len(executor.calls) == 1


async def test_find_reusable_skips_missing_meta_json(tmp_path: Path) -> None:
    runs_root = tmp_path / ".claudeloop" / "runs"
    old_run = runs_root / "20260814T120000Z-abcd1234"
    old_run.mkdir(parents=True)
    (old_run / "events.jsonl").write_text(
        json.dumps({"event_type": "chatter.assistant", "payload": {"text": "{}"}})
    )
    executor = FakeExecutor(CommandResult(0, "", "Run id: 20260814T130000Z-abcd1234\n"))
    process = ClaudeLoopProcess(executor=executor, max_turns=1, max_dollars=0.1)
    new_run = runs_root / "20260814T130000Z-abcd1234"
    new_run.mkdir()
    (new_run / "events.jsonl").write_text(
        json.dumps({"event_type": "chatter.assistant", "payload": {"text": "{}"}})
    )
    await process.run(spec(tmp_path))
    assert len(executor.calls) == 1


# --- _looks_structured edge cases -------------------------------------------


def test_looks_structured_rejects_unclosed_fence() -> None:
    from vibey.infrastructure.engine.services.claudeloop_process import ClaudeloopProcess

    assert ClaudeloopProcess._looks_structured('```json\n{"a":1}') is False


def test_looks_structured_rejects_non_dict() -> None:
    from vibey.infrastructure.engine.services.claudeloop_process import ClaudeloopProcess

    assert ClaudeloopProcess._looks_structured("[1, 2, 3]") is False


def test_looks_structured_rejects_invalid_json() -> None:
    from vibey.infrastructure.engine.services.claudeloop_process import ClaudeloopProcess

    assert ClaudeloopProcess._looks_structured("not json at all") is False


def test_reported_run_id_skips_invalid_format() -> None:
    from vibey.infrastructure.engine.services.claudeloop_process import ClaudeloopProcess

    stderr = "Run id: !!!invalid\nRun id: valid-20260814T120000Z\n"
    assert ClaudeloopProcess._reported_run_id(stderr) == "valid-20260814T120000Z"


async def test_find_reusable_skips_plan_outside_plans_root(tmp_path: Path) -> None:
    runs_root = tmp_path / ".claudeloop" / "runs"
    old_run = runs_root / "20260814T120000Z-abcd1234"
    old_run.mkdir(parents=True)
    outside_plan = tmp_path / "outside" / "plan.md"
    outside_plan.parent.mkdir(parents=True)
    outside_plan.write_text("# Bounded DESIGN research\n")
    (old_run / "meta.json").write_text(json.dumps({"plan_path": str(outside_plan)}))
    (old_run / "events.jsonl").write_text(
        json.dumps({"event_type": "chatter.assistant", "payload": {"text": "{}"}})
    )
    executor = FakeExecutor(CommandResult(0, "", "Run id: 20260814T130000Z-abcd1234\n"))
    process = ClaudeLoopProcess(executor=executor, max_turns=1, max_dollars=0.1)
    new_run = runs_root / "20260814T130000Z-abcd1234"
    new_run.mkdir()
    (new_run / "events.jsonl").write_text(
        json.dumps({"event_type": "chatter.assistant", "payload": {"text": "{}"}})
    )
    await process.run(spec(tmp_path))
    assert len(executor.calls) == 1


def _events(run_dir: Path, lines: list[dict]) -> None:
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "events.jsonl").write_text("\n".join(json.dumps(line) for line in lines))


def _run_dir(tmp_path: Path, run_id: str) -> Path:
    return tmp_path / ".claudeloop" / "runs" / run_id


_RID = "9651ebf4-fe65-4193-96f2-177a36ce9cfa"


async def test_a_completed_run_reports_the_spend_its_events_recorded(tmp_path: Path) -> None:
    """The DESIGN path used to read events.jsonl for the last assistant
    message and throw the rest away, so cost_usd -- sitting one line
    further down the same file -- never reached the ledger and the budget
    brake computed zero for the whole phase."""
    _events(
        _run_dir(tmp_path, _RID),
        [
            {"event_type": "turn.completed", "payload": {"cost_usd": 0.4416597}},
            {"event_type": "turn.completed", "payload": {"cost_usd": 0.25}},
            {"event_type": "chatter.assistant", "payload": {"text": "done"}},
        ],
    )
    process = ClaudeLoopProcess(
        executor=FakeExecutor(CommandResult(0, "", f"Run id: {_RID}")),
        max_turns=5,
        max_dollars=10,
    )
    result = await process.run(spec(tmp_path))

    assert result.turns == 2
    assert result.cost_usd == pytest.approx(0.6916597)


async def test_the_recorder_receives_the_spend_so_the_brake_can_see_it(tmp_path: Path) -> None:
    _events(
        _run_dir(tmp_path, _RID),
        [{"event_type": "turn.completed", "payload": {"cost_usd": 1.5}}],
    )
    seen: list[tuple[int, float]] = []

    async def recorder(turns: int, dollars: float) -> None:
        seen.append((turns, dollars))

    process = ClaudeLoopProcess(
        executor=FakeExecutor(CommandResult(0, "", f"Run id: {_RID}")),
        max_turns=5,
        max_dollars=10,
        spend_recorder=recorder,
    )
    await process.run(spec(tmp_path))

    assert seen == [(1, 1.5)]


async def test_a_turn_without_usable_cost_still_counts_as_a_turn(tmp_path: Path) -> None:
    """A run whose accounting is partial must still report the turns it
    took; silently dropping them would understate spend."""
    _events(
        _run_dir(tmp_path, _RID),
        [
            {"event_type": "turn.completed", "payload": {}},
            {"event_type": "turn.completed", "payload": {"cost_usd": "not a number"}},
            {"event_type": "turn.completed", "payload": {"cost_usd": True}},
            {"event_type": "turn.completed"},
            {"not json at all": 1},
            {"event_type": "sdk.message", "payload": {"total_cost_usd": 99.0}},
        ],
    )
    process = ClaudeLoopProcess(
        executor=FakeExecutor(CommandResult(0, "", f"Run id: {_RID}")),
        max_turns=5,
        max_dollars=10,
    )
    result = await process.run(spec(tmp_path))

    # Four turn.completed events, none with a usable cost. sdk.message's
    # total_cost_usd is a running total, not a turn cost -- counting it
    # would double every run.
    assert result.turns == 4
    assert result.cost_usd == 0.0


async def test_a_run_with_no_events_file_reports_no_spend(tmp_path: Path) -> None:
    process = ClaudeLoopProcess(
        executor=FakeExecutor(CommandResult(0, "", f"Run id: {_RID}")),
        max_turns=5,
        max_dollars=10,
    )
    (tmp_path / ".claudeloop" / "runs" / _RID).mkdir(parents=True)
    result = await process.run(spec(tmp_path))

    assert (result.turns, result.cost_usd) == (0, 0.0)


async def test_a_free_run_is_not_reported_to_the_recorder(tmp_path: Path) -> None:
    """Zero turns and zero dollars is not a spend event; writing one would
    add noise to the ledger the brake has to scan."""
    seen: list[tuple[int, float]] = []

    async def recorder(turns: int, dollars: float) -> None:
        seen.append((turns, dollars))

    _events(_run_dir(tmp_path, _RID), [{"event_type": "chatter.assistant", "payload": {}}])
    process = ClaudeLoopProcess(
        executor=FakeExecutor(CommandResult(0, "", f"Run id: {_RID}")),
        max_turns=5,
        max_dollars=10,
        spend_recorder=recorder,
    )
    await process.run(spec(tmp_path))

    assert seen == []


async def test_the_design_session_is_spawned_with_claudeloops_environment_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """DESIGN and DECOMPOSE run claudeloop too, and it runs shell commands the model
    chose. It gets claudeloop's allow-listed environment, not the worker's copy."""
    from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
        ClaudeloopLocalDescriptors,
    )
    from vibey.infrastructure.engine.services.engine_environment_policy import (
        EngineEnvironmentPolicy,
    )

    monkeypatch.setenv("VIBEY_PG_URL", "postgresql://vibey:secret@db/vibey")
    monkeypatch.setenv("GH_TOKEN", "ghp_secret")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "own-credential")
    result = await AsyncSubprocessExecutor().execute((sys.executable, "-c", _PRINT_ENV))

    env = json.loads(result.stdout)
    built = EngineEnvironmentPolicy().environment(ClaudeloopLocalDescriptors.CLAUDELOOP).build()
    assert built.items() <= env.items()
    assert env["ANTHROPIC_API_KEY"] == "own-credential"
    assert "VIBEY_PG_URL" not in env
    assert "GH_TOKEN" not in env


async def test_an_injected_environment_is_the_one_used() -> None:
    class _Fixed:
        def build(self) -> dict[str, str]:
            return {"ONLY": "this"}

    result = await AsyncSubprocessExecutor(environment=_Fixed()).execute(
        (sys.executable, "-c", _PRINT_ENV)
    )

    env = json.loads(result.stdout)
    assert env["ONLY"] == "this"
    assert "HOME" not in env


async def test_a_run_not_asked_for_web_search_is_not_given_it(tmp_path: Path) -> None:
    """The descriptor no longer gives every claudeloop run `--web-search` and
    `--deep-research` (SP-LOOPS Phase 4, R4), so only a caller that asks for web search, as
    DESIGN's bounded research does, gets it."""
    run_id = "20260814T120000Z-abcd1234"
    events = tmp_path / ".claudeloop" / "runs" / run_id / "events.jsonl"
    events.parent.mkdir(parents=True)
    events.write_text(
        json.dumps({"event_type": "chatter.assistant", "payload": {"text": "done"}}) + "\n"
    )
    executor = FakeExecutor(CommandResult(0, "", f"Run id: {run_id}\nTrace id: trace-1\n"))
    process = ClaudeLoopProcess(executor=executor, max_turns=1, max_dollars=0.25)

    await process.run(spec(tmp_path))

    assert "--web-search" not in executor.calls[0]
    assert "--deep-research" not in executor.calls[0]


async def test_the_session_runs_the_claudeloop_vibey_itself_finds(tmp_path: Path) -> None:
    """The session's PATH has vibey's virtualenv removed, so a bare name ran whatever older
    install came next: not the one `vibey doctor` checked and BUILD runs."""
    executor = FakeExecutor(CommandResult(0, "", "Run id: 20260814T120000Z-abcd1234\n"))
    process = ClaudeLoopProcess(
        executor=executor,
        max_turns=1,
        max_dollars=0.1,
        locator=FakeLocator("/venv/bin/claudeloop"),
    )

    await process.run(spec(tmp_path))

    assert executor.calls[0][0] == "/venv/bin/claudeloop"


def test_looks_structured_reads_past_the_done_marker() -> None:
    """A failed or replayed run whose reply ends in the marker was paid for: it is reused."""
    reply = '{"a": 1}\n\nCLAUDELOOP_TASK_FULLY_COMPLETE\n{"complete": true}'

    assert ClaudeloopProcess._looks_structured(reply) is True
