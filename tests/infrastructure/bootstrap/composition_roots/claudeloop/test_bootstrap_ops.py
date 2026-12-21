# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Real-filesystem tests for the claudeloop operator façade (bootstrap_ops)."""

from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path
from typing import Any

import pytest

from vibey.bootstrap.claudeloop.services.bootstrap_ops import BootstrapOps
from vibey.infrastructure.claudeloop.repositories.git_save_point_store import GitSavePointStore
from vibey.infrastructure.claudeloop.services.run_directory import RunDirectory
from vibey.infrastructure.claudeloop.services.run_snapshot_builder import RunSnapshotBuilder
from vibey.infrastructure.claudeloop.services.rundir import Rundir

DEAD_PID = 2_147_483_000  # well above any real pid; os.kill reports ProcessLookupError


def _run(cwd: Path, run_id: str = "r1", **meta: Any) -> RunDirectory:
    directory = RunDirectory.create(Rundir.runs_root_for(cwd), cwd=cwd, run_id=run_id)
    if meta:
        directory.update_meta(**meta)
    return directory


def _git(path: Path) -> None:
    for args in (
        ["init", "-q"],
        ["config", "user.email", "t@example.invalid"],
        ["config", "user.name", "T"],
    ):
        subprocess.run(["git", *args], cwd=path, check=True, capture_output=True)
    (path / "a.txt").write_text("one", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=path, check=True, capture_output=True)
    subprocess.run(
        ["git", "commit", "-qm", "init", "--no-verify"], cwd=path, check=True, capture_output=True
    )


def _events(directory: RunDirectory, *lines: str) -> None:
    directory.events_path.write_text("".join(line + "\n" for line in lines), encoding="utf-8")


class TestLastResponseText:
    def test_no_events_file_is_empty(self, tmp_path: Path) -> None:
        d = _run(tmp_path)
        d.events_path.unlink(missing_ok=True)
        assert BootstrapOps.last_response_text(tmp_path) == ""
        assert BootstrapOps.copy_response(tmp_path) == ""

    def test_skips_bad_lines_and_blank_texts_then_finds_assistant_text(
        self, tmp_path: Path
    ) -> None:
        d = _run(tmp_path)
        _events(
            d,
            json.dumps({"event_type": "chatter.assistant", "payload": {"text": "wanted"}}),
            json.dumps({"event_type": "chatter.assistant", "payload": {"text": "   "}}),
            json.dumps({"event_type": "chatter.assistant", "payload": "not a dict"}),
            "{not json",
        )
        assert BootstrapOps.last_response_text(tmp_path, "r1") == "wanted"

    def test_result_message_when_no_assistant_text(self, tmp_path: Path) -> None:
        d = _run(tmp_path)
        _events(
            d,
            json.dumps(
                {
                    "event_type": "sdk.message",
                    "payload": {"type": "ResultMessage", "result": "done"},
                }
            ),
            json.dumps(
                {"event_type": "sdk.message", "payload": {"type": "ResultMessage", "result": " "}}
            ),
        )
        assert BootstrapOps.last_response_text(tmp_path) == "done"

    def test_nothing_usable_is_empty(self, tmp_path: Path) -> None:
        d = _run(tmp_path)
        _events(d, json.dumps({"event_type": "other", "payload": {}}))
        assert BootstrapOps.last_response_text(tmp_path) == ""


class TestRunListingAndStatus:
    def test_list_runs_marks_dead_active_run_orphaned(self, tmp_path: Path) -> None:
        d = _run(tmp_path, pid=DEAD_PID, status="active")
        rows = BootstrapOps.list_runs(tmp_path)
        assert [(r["run_id"], r["status"]) for r in rows] == [("r1", "orphaned")]
        assert d.read_meta().status == "orphaned"

    def test_list_runs_keeps_live_and_finished_status(self, tmp_path: Path) -> None:
        _run(tmp_path, "live", pid=os.getpid(), status="active")
        _run(tmp_path, "done", pid=DEAD_PID, status="finished")
        statuses = {r["run_id"]: r["status"] for r in BootstrapOps.list_runs(tmp_path)}
        assert statuses == {"live": "active", "done": "finished"}

    def test_run_status_orphaned_reads_live_status_and_snapshot(self, tmp_path: Path) -> None:
        d = _run(tmp_path, pid=DEAD_PID, status="waiting")
        (d.root / "status.json").write_text(
            json.dumps({"status": "active", "phase": "build", "turns_spent": 3}),
            encoding="utf-8",
        )
        d.snapshots_root.mkdir(parents=True, exist_ok=True)
        (d.snapshots_root / "latest.json").write_text("{}", encoding="utf-8")
        out = BootstrapOps.run_status(tmp_path, "r1")
        assert out["status"] == "orphaned"
        assert out["pid_alive"] is False
        assert out["phase"] == "build"
        assert out["turns_spent"] == 3
        assert out["snapshot_latest_path"] == str(d.snapshots_root / "latest.json")

    def test_run_status_without_status_file(self, tmp_path: Path) -> None:
        _run(tmp_path, pid=os.getpid(), status="active")
        out = BootstrapOps.run_status(tmp_path)
        assert out["status"] == "active"
        assert out["pid_alive"] is True
        assert out["snapshot_latest_path"] is None
        assert out["turns_spent"] is None


class TestSnapshotAndBus:
    def test_emit_snapshot_copies_to_out(self, tmp_path: Path) -> None:
        d = _run(tmp_path)
        out = tmp_path / "deep" / "copy.json"
        ref = BootstrapOps.emit_snapshot(tmp_path, run_id="r1", bundle=False, out=out)
        assert out.is_file()
        assert ref.path
        assert (d.root / "snapshots" / "latest.json").is_file()

    def test_emit_snapshot_latest_fallback_branch(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        d = _run(tmp_path)
        real = RunSnapshotBuilder.emit

        def emit_then_hide(self: Any, reason: Any, **kw: Any) -> Any:
            ref = real(self, reason, **kw)
            if (
                ref is not None
                and (d.root / ref.path).is_file()
                and ref.path != ("snapshots/latest.json")
            ):
                (d.root / ref.path).unlink()
            return ref

        monkeypatch.setattr(RunSnapshotBuilder, "emit", emit_then_hide)
        out = tmp_path / "o.json"
        BootstrapOps.emit_snapshot(tmp_path, run_id="r1", bundle=False, out=out)
        assert out.read_text(encoding="utf-8") == (d.snapshots_root / "latest.json").read_text(
            encoding="utf-8"
        )

    def test_watch_bus_prints_without_follow(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        d = _run(tmp_path)
        (d.root / "bus.jsonl").write_text('{"a": 1}\n', encoding="utf-8")
        BootstrapOps.watch_bus(tmp_path, follow=False)
        assert capsys.readouterr().out == '{"a": 1}\n'

    def test_watch_bus_empty_file_prints_nothing(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        d = _run(tmp_path)
        (d.root / "bus.jsonl").write_text("", encoding="utf-8")
        BootstrapOps.watch_bus(tmp_path, run_id="r1", follow=False)
        assert capsys.readouterr().out == ""

    def test_watch_bus_without_file_prints_nothing(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        d = _run(tmp_path)
        (d.root / "bus.jsonl").unlink(missing_ok=True)
        BootstrapOps.watch_bus(tmp_path, run_id="r1", follow=False)
        assert capsys.readouterr().out == ""

    def test_watch_bus_follow_reads_new_data_each_poll(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        d = _run(tmp_path)
        bus = d.root / "bus.jsonl"
        bus.write_text("first\n", encoding="utf-8")
        polls: list[float] = []

        def fake_sleep(seconds: float) -> None:
            polls.append(seconds)
            if len(polls) == 1:
                with bus.open("a", encoding="utf-8") as f:
                    f.write("second\n")
                return
            raise KeyboardInterrupt

        monkeypatch.setattr(time, "sleep", fake_sleep)
        with pytest.raises(KeyboardInterrupt):
            BootstrapOps.watch_bus(tmp_path, follow=True, poll_seconds=0.5)
        assert capsys.readouterr().out == "first\nsecond\n"
        assert polls == [0.5, 0.5]


class TestTailEvents:
    def _chatter_file(self, d: RunDirectory) -> None:
        _events(
            d,
            json.dumps({"event_type": "chatter.tool", "payload": {}}),
            "garbage",
            json.dumps({"event_type": "sdk.message", "payload": {}}),
        )

    def test_whole_chunk(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        d = _run(tmp_path)
        self._chatter_file(d)
        BootstrapOps.tail_events(tmp_path)
        out = capsys.readouterr().out
        assert "chatter.tool" in out and "garbage" in out and "sdk.message" in out

    def test_chatter_only_filters(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        d = _run(tmp_path)
        self._chatter_file(d)
        BootstrapOps.tail_events(tmp_path, chatter_only=True)
        out = capsys.readouterr().out
        assert "chatter.tool" in out
        assert "garbage" not in out and "sdk.message" not in out

    def test_no_file_prints_nothing(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        d = _run(tmp_path)
        d.events_path.unlink(missing_ok=True)
        BootstrapOps.tail_events(tmp_path, since_bytes=0)
        assert capsys.readouterr().out == ""

    def test_follow_polls_until_interrupted(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        d = _run(tmp_path)
        _events(d, "one")
        calls: list[float] = []

        def fake_sleep(seconds: float) -> None:
            calls.append(seconds)
            if len(calls) == 1:
                with d.events_path.open("a", encoding="utf-8") as f:
                    f.write("two\n")
                return
            raise KeyboardInterrupt

        monkeypatch.setattr(time, "sleep", fake_sleep)
        with pytest.raises(KeyboardInterrupt):
            BootstrapOps.tail_events(tmp_path, follow=True, poll_seconds=0.1)
        assert capsys.readouterr().out == "one\ntwo\n"


class TestResourceGuards:
    def test_server_tool_kinds_refused_on_a_local_backend(self, tmp_path: Path) -> None:
        from vibey.domain.claudeloop.models.backend_profile_error import BackendProfileError

        _run(tmp_path, backend="local:http://127.0.0.1:11434")
        with pytest.raises(BackendProfileError, match="server-side tools"):
            BootstrapOps.enqueue_resource(tmp_path, action="add", kind="web-search", value="on")
        # Removing one is always allowed.
        result = BootstrapOps.enqueue_resource(tmp_path, action="rm", kind="web-search", value="x")
        assert result.run_id == "r1"


class TestSavepoints:
    def test_list_and_unwind(self, tmp_path: Path) -> None:
        _git(tmp_path)
        d = _run(tmp_path, pid=DEAD_PID, status="stopped")
        store = GitSavePointStore(cwd=tmp_path, index_path=d.savepoints_path)
        assert BootstrapOps.list_savepoints(tmp_path) == []
        first = store.create(run_id="r1", label="one")
        (tmp_path / "a.txt").write_text("two", encoding="utf-8")
        store.create(run_id="r1", label="two", message="change")
        rows = BootstrapOps.list_savepoints(tmp_path, "r1")
        assert [r["n"] for r in rows] == [1, 2]
        assert first is not None
        out = BootstrapOps.unwind_savepoint(tmp_path, "1", backup=True)
        assert out["to_n"] == 1
        assert (tmp_path / "a.txt").read_text(encoding="utf-8") == "one"

    def test_unwind_refuses_while_run_is_alive(self, tmp_path: Path) -> None:
        _git(tmp_path)
        _run(tmp_path, pid=os.getpid(), status="active")
        with pytest.raises(RuntimeError, match="still active"):
            BootstrapOps.unwind_savepoint(tmp_path, "1")

    def test_unwind_active_but_dead_pid_proceeds_to_store(self, tmp_path: Path) -> None:
        _git(tmp_path)
        d = _run(tmp_path, pid=DEAD_PID, status="active")
        store = GitSavePointStore(cwd=tmp_path, index_path=d.savepoints_path)
        store.create(run_id="r1", label="one")
        out = BootstrapOps.unwind_savepoint(tmp_path, "1", backup=False)
        assert out["to_n"] == 1


class TestResetProjectState:
    def test_requires_yes(self, tmp_path: Path) -> None:
        with pytest.raises(ValueError, match="--yes"):
            BootstrapOps.reset_project_state(tmp_path, yes=False)

    def test_missing_control_plane(self, tmp_path: Path) -> None:
        with pytest.raises(FileNotFoundError, match="no control plane"):
            BootstrapOps.reset_project_state(tmp_path, yes=True)

    def test_refuses_with_live_run(self, tmp_path: Path) -> None:
        _run(tmp_path, pid=os.getpid(), status="active")
        with pytest.raises(RuntimeError, match="still active"):
            BootstrapOps.reset_project_state(tmp_path, yes=True)
        assert (tmp_path / ".claudeloop").exists()

    def test_removes_the_tree(self, tmp_path: Path) -> None:
        _run(tmp_path, pid=DEAD_PID, status="active")
        out = BootstrapOps.reset_project_state(tmp_path, yes=True)
        assert out == {"path": str(tmp_path / ".claudeloop")}
        assert not (tmp_path / ".claudeloop").exists()
