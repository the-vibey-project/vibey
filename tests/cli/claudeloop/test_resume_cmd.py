# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests for cli/commands/resume.py — resume command error and success paths."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest
from click.testing import Result
from typer.testing import CliRunner

from tests.fakes.claudeloop_cli import ClaudeloopResumeFakes
from vibey.application.claudeloop.contracts.run_result import RunResult
from vibey.cli.claudeloop.controllers.app import App
from vibey.domain.claudeloop.models.invalid_session_selector_error import (
    InvalidSessionSelectorError,
)
from vibey.domain.claudeloop.models.session_ref import SessionRef

runner = CliRunner()
_ENV = {"NO_COLOR": "1", "TERM": "dumb"}


def _invoke(tmp_path: Path, fakes: ClaudeloopResumeFakes, *args: str) -> Result:
    return runner.invoke(
        App.app,
        ["resume", "--cwd", str(tmp_path), *args],
        env={**_ENV, "HOME": str(tmp_path)},
        obj=fakes.composition(),
    )


class TestResumeSuccess:
    @pytest.mark.parametrize(
        ("success", "reason", "exit_code"),
        [
            (True, "done", 0),
            (False, "credits exhausted", 1),
            (False, "stopped by operator", 130),
        ],
    )
    def test_resume_with_session_id(
        self, tmp_path: Path, success: bool, reason: str, exit_code: int
    ) -> None:
        fakes = ClaudeloopResumeFakes(tmp_path, result=RunResult(success, reason, None, 1, 0.0))

        result = _invoke(tmp_path, fakes, "--session-id", "sess-123")

        assert result.exit_code == exit_code, result.output
        assert fakes.builds[0]["resume"] == "sess-123"
        assert fakes.configured_logging == 1
        assert fakes.resumes == ["Continue exactly where you left off."]
        if success:
            assert "Done:" in result.output

    def test_resume_auto_resolve_no_sessions(self, tmp_path: Path) -> None:
        fakes = ClaudeloopResumeFakes(
            tmp_path, resolve_error=InvalidSessionSelectorError("no sessions")
        )

        result = _invoke(tmp_path, fakes)

        assert result.exit_code == 1
        assert "no sessions" in result.output
        assert fakes.builds == []

    def test_resume_auto_resolve_success(self, tmp_path: Path) -> None:
        """No --session-id and a resolvable session: prints the "most recent session"
        warning banner, then resumes it."""
        ref = SessionRef(
            session_id="resolved-session", cwd=str(tmp_path), last_modified=datetime.now(UTC)
        )
        fakes = ClaudeloopResumeFakes(tmp_path, ref=ref)

        result = _invoke(tmp_path, fakes)

        assert result.exit_code == 0, result.output
        assert "WARNING" in result.output
        assert "resolved-session" in result.output
        assert "Done:" in result.output
        assert fakes.resolved == [str(tmp_path.resolve())]


class TestResumeStreamUi:
    def test_resume_stream_ui_thread_runs_and_handles_runtime_error(self, tmp_path: Path) -> None:
        """--stream-ui starts the UI thread and swallows a RuntimeError (e.g. no TTY)."""
        fakes = ClaudeloopResumeFakes(tmp_path, ui_error="no tty available")

        result = _invoke(tmp_path, fakes, "--session-id", "sess-123", "--stream-ui")

        assert result.exit_code == 0, result.output
        assert "no tty available" in result.output
        assert fakes.ui_runs == 1


class TestResumeErrors:
    def test_resume_invalid_wind_down_at(self) -> None:
        result = runner.invoke(
            App.app,
            ["resume", "--session-id", "sess-123", "--wind-down-at", "not-a-valid-time"],
            env=_ENV,
        )
        assert result.exit_code == 2
        assert "Invalid --wind-down-at" in result.output
