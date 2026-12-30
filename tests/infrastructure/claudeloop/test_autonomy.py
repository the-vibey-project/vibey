# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests for infrastructure/agent/autonomy.py — never-block-on-human hooks."""

from __future__ import annotations

from pathlib import Path

import pytest

from vibey.infrastructure.claudeloop.services.autonomy import Autonomy


class TestConstants:
    def test_autonomy_prompt_fragment_is_nonempty(self) -> None:
        assert len(Autonomy.AUTONOMY_SYSTEM_PROMPT_FRAGMENT) > 50
        assert "autonomously" in Autonomy.AUTONOMY_SYSTEM_PROMPT_FRAGMENT


class TestDenyAskUserQuestion:
    @pytest.mark.asyncio
    async def test_non_ask_tool_returns_empty(self) -> None:
        result = await Autonomy._deny_ask_user_question(
            {"tool_name": "Bash"},
            None,
            {},
        )
        assert result == {}

    @pytest.mark.asyncio
    async def test_ask_user_question_returns_deny(self) -> None:
        result = await Autonomy._deny_ask_user_question(
            {"tool_name": "AskUserQuestion"},
            None,
            {},
        )
        assert result["hookSpecificOutput"]["permissionDecision"] == "deny"
        assert "autonomously" in result["hookSpecificOutput"]["permissionDecisionReason"]


class TestAutoAllowPermissionRequest:
    @pytest.mark.asyncio
    async def test_returns_empty(self) -> None:
        result = await Autonomy._auto_allow_permission_request({}, None, {})
        assert result == {}


class TestLogNotification:
    @pytest.mark.asyncio
    async def test_returns_empty(self) -> None:
        result = await Autonomy._log_notification({"message": "hello"}, None, {})
        assert result == {}


class TestBuildHooks:
    def test_hook_structure(self) -> None:
        hooks = Autonomy.build_hooks()
        assert "PreToolUse" in hooks
        assert "PermissionRequest" in hooks
        assert "Notification" in hooks
        assert len(hooks["PreToolUse"]) == 1
        assert hooks["PreToolUse"][0].matcher == "AskUserQuestion"


async def _decide(root: Path, tool: str, key: str, value: str) -> str:
    (matcher,) = [
        m
        for m in Autonomy.build_hooks(confine_to=(root,))["PreToolUse"]
        if "Write" in str(m.matcher)
    ]
    out = await matcher.hooks[0](
        {"tool_name": tool, "tool_input": {key: value}, "cwd": str(root)},  # type: ignore[arg-type]
        None,
        {"signal": None},
    )
    return str(out.get("hookSpecificOutput", {}).get("permissionDecision", "allow"))  # type: ignore[union-attr]


async def test_a_confined_session_writes_only_inside_its_roots(tmp_path: Path) -> None:
    root = tmp_path / "worktree"
    root.mkdir()
    (root / "out").symlink_to(Path.home())
    outside = str(Path.home() / "operators-file.md")

    assert await _decide(root, "Edit", "file_path", str(root / "a.py")) == "allow"
    assert await _decide(root, "Write", "file_path", "src/new.py") == "allow"
    assert await _decide(root, "Edit", "file_path", outside) == "deny"
    assert await _decide(root, "Write", "file_path", "out/escaped.md") == "deny"
    assert await _decide(root, "NotebookEdit", "notebook_path", outside) == "deny"


def test_an_unconfined_session_has_no_write_hook() -> None:
    assert [m.matcher for m in Autonomy.build_hooks()["PreToolUse"]] == ["AskUserQuestion"]


async def test_a_file_tool_that_names_no_file_is_left_to_the_tool(tmp_path: Path) -> None:
    assert await _decide(tmp_path, "Edit", "other", "x") == "allow"
