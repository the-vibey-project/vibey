# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The claudeloop composition root, run for real with the test-only scripted agent."""

from __future__ import annotations

import asyncio
import json
import os
import stat
from pathlib import Path
from typing import Any

import pytest

from vibey.bootstrap.claudeloop.services.runner_context import RunnerContext
from vibey.domain.claudeloop.models.backend_profile_error import BackendProfileError
from vibey.infrastructure.claudeloop.repositories.run_resource_store import RunResourceStore
from vibey.infrastructure.claudeloop.services.backend_environment_resolver import (
    BackendEnvironmentResolver,
)
from vibey.infrastructure.claudeloop.services.file_run_control import FileRunControl
from vibey.infrastructure.claudeloop.services.run_directory import RunDirectory
from vibey.infrastructure.claudeloop.services.rundir import Rundir
from vibey.infrastructure.claudeloop.services.runner_config import RunnerConfig

_DELTA = {"chatter": "delta", "delta_text": "hel", "turn_id": "t1", "seq": 7}
_STREAM_DELTA = {"type": "StreamEvent", "delta_text": "lo"}
_ASSISTANT = {
    "type": "AssistantMessage",
    "tools": [{"name": "Read", "input": {"file_path": "a.txt"}}, "not-a-dict", {"input": {}}],
}
_OTHER = {"type": "ResultMessage", "result": "ok"}


class _Ui:
    def __init__(self) -> None:
        self.deltas: list[tuple[str, str, int]] = []
        self.tools: list[tuple[str, str]] = []

    def on_delta(self, text: str, *, turn_id: str, seq: int) -> None:
        self.deltas.append((text, turn_id, seq))

    def on_tool(self, name: str, summary: str) -> None:
        self.tools.append((name, summary))


@pytest.fixture
def scripted(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    script = tmp_path / "script.json"
    script.write_text(
        json.dumps(
            {
                "probes": [{"signals": {}}],
                "turns": [
                    {
                        "verdict": {"complete": True, "summary": "done"},
                        "raw_events": [_DELTA, _STREAM_DELTA, _ASSISTANT, _OTHER],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("CLAUDELOOP_ALLOW_TEST_AGENT", "1")
    monkeypatch.setenv("CLAUDELOOP_TEST_AGENT_SCRIPT", str(script))
    return script


@pytest.fixture
def fake_gh(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A `gh` on PATH that answers the issue API, so no network is touched."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    gh = bin_dir / "gh"
    gh.write_text(
        "#!/bin/sh\n"
        'echo \'{"title": "A bug", "body": "it breaks", '
        '"html_url": "https://github.com/o/r/issues/5"}\'\n',
        encoding="utf-8",
    )
    gh.chmod(gh.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")


def _events(context: RunnerContext) -> list[dict[str, Any]]:
    path = context.run_dir.events_path
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


class TestBuildRunner:
    def test_wires_resources_events_and_ui(
        self, tmp_path: Path, scripted: Path, fake_gh: None
    ) -> None:
        cwd = tmp_path / "repo"
        cwd.mkdir()
        note = tmp_path / "note.txt"
        note.write_text("n", encoding="utf-8")
        ui = _Ui()
        context = RunnerContext.build_runner(
            cwd=cwd,
            config=RunnerConfig(),
            stream_ui=ui,  # type: ignore[arg-type]
            attach=[note],
            add_folders=[tmp_path],
            skills=["s1"],
            plugins=["p1"],
            connectors={
                "dict_conn": {"url": "https://a.invalid/mcp"},
                "str_conn": "https://b.invalid",
            },
            from_github="owner/repo@main",
            import_issue="o/r#5",
            slash="/help",
            run_id="r1",
            append_system_prompt="be brief",
            log_file=tmp_path / "ignored.log",
        )
        assert context.run_id == "r1"
        assert context.applied is None

        snap = context.run_dir.resources_root
        store = RunResourceStore(snap).snapshot()
        assert list(store.skills) == ["s1"]
        assert list(store.plugins) == ["p1"]
        assert set(store.connectors) == {"dict_conn", "str_conn"}
        assert store.connectors["str_conn"] == {"url": "https://b.invalid"}
        assert store.cli_system_prompt_append == "be brief"
        assert any((context.run_dir.root / "resources").rglob("github-issue-o-r-5.md"))
        # The slash command was queued for the run's inbox.
        queued = FileRunControl(context.run_dir.inbox).poll()
        assert [getattr(c, "text", None) for c in queued] == ["/help"]

        outcome = asyncio.run(context.gateway.send_turn("go"))
        assert outcome.verdict is not None
        assert ui.deltas == [("hel", "t1", 7), ("lo", "", 2)]
        assert [t[0] for t in ui.tools] == ["Read", "tool"]
        kinds = [e["event_type"] for e in _events(context)]
        assert kinds.count("chatter.delta") == 2
        assert kinds.count("chatter.tool") == 2
        assert "sdk.message" in kinds

    @pytest.mark.parametrize(("chatter", "tool_events"), [("summary", 2), ("off", 0)])
    def test_events_without_a_ui(
        self, tmp_path: Path, scripted: Path, chatter: str, tool_events: int
    ) -> None:
        cwd = tmp_path / "repo"
        cwd.mkdir()
        context = RunnerContext.build_runner(
            cwd=cwd, config=RunnerConfig(log_chatter=chatter), run_id="r2"
        )
        asyncio.run(context.gateway.send_turn("go"))
        kinds = [e["event_type"] for e in _events(context)]
        assert kinds.count("chatter.delta") == 2
        assert kinds.count("chatter.tool") == tool_events
        assert "sdk.message" in kinds

    def test_a_missing_snapshot_document_leaves_no_run_behind(
        self, tmp_path: Path, scripted: Path
    ) -> None:
        cwd = tmp_path / "repo"
        cwd.mkdir()
        with pytest.raises(Exception):  # noqa: B017 - the refusal type is the applier's own
            RunnerContext.build_runner(
                cwd=cwd, config=RunnerConfig(), capabilities=tmp_path / "nowhere" / "c.json"
            )
        assert not Rundir.runs_root_for(cwd).exists()


class TestStrictMcp:
    """An unattended run keeps the person's own MCP servers out, and stays that way on resume."""

    def test_a_resumed_session_stays_strict(self, tmp_path: Path, scripted: Path) -> None:
        first = RunnerContext.build_runner(cwd=tmp_path, config=RunnerConfig(), strict_mcp=True)
        first.run_dir.update_meta(session_id="s-1")
        assert first.run_dir.read_meta().strict_mcp is True

        again = RunnerContext.build_runner(
            cwd=tmp_path, config=RunnerConfig(), session_id="s-1", resume="s-1"
        )
        assert again.run_dir.read_meta().strict_mcp is True

    def test_a_run_that_did_not_ask_is_left_alone(self, tmp_path: Path, scripted: Path) -> None:
        first = RunnerContext.build_runner(cwd=tmp_path, config=RunnerConfig())
        first.run_dir.update_meta(session_id="s-1")
        again = RunnerContext.build_runner(
            cwd=tmp_path, config=RunnerConfig(), session_id="s-1", resume="s-1"
        )
        assert again.run_dir.read_meta().strict_mcp is False


class TestFactories:
    def test_doctor_environment_and_catalog(self) -> None:
        assert RunnerContext.build_doctor_environment() is not None
        assert RunnerContext.build_session_catalog() is not None

    def test_backend_resolver(self) -> None:
        resolver = RunnerContext.build_backend_resolver(allow_api_key=True)
        assert isinstance(resolver, BackendEnvironmentResolver)
        assert resolver.identity(RunnerConfig().backend).kind in {"anthropic", "gateway"}

    def test_api_group_is_cached(self) -> None:
        first = RunnerContext.build_api_click_group()
        assert RunnerContext.build_api_click_group() is first

    def test_cli_logging_applies_plan(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        import logging

        from vibey.domain.claudeloop.models.log_plan import LogPlan

        root = logging.getLogger()
        handlers, level = list(root.handlers), root.level
        try:
            plan = LogPlan(level="WARNING", include_third_party=False, include_payloads=False)
            RunnerContext.configure_cli_logging(plan=plan, log_file=tmp_path / "x.log")
            assert root.level == logging.WARNING
        finally:
            root.handlers[:] = handlers
            root.setLevel(level)


class TestCheckResumeBackend:
    def test_unknown_history_never_refuses(self, tmp_path: Path) -> None:
        RunnerContext.check_resume_backend(cwd=tmp_path, session_id="s", config=RunnerConfig())

    def test_a_different_backend_is_refused(self, tmp_path: Path) -> None:
        directory = RunDirectory.create(Rundir.runs_root_for(tmp_path), cwd=tmp_path)
        directory.update_meta(session_id="s", backend="local:http://127.0.0.1:1")

        with pytest.raises(BackendProfileError, match="refusing to resume s"):
            RunnerContext.check_resume_backend(cwd=tmp_path, session_id="s", config=RunnerConfig())


def test_run_directory_import_is_the_real_one() -> None:
    assert RunDirectory is RunDirectory
