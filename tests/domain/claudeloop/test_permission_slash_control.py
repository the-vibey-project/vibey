# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import pytest

from vibey.domain.claudeloop.models.approve_tool_command import ApproveToolCommand
from vibey.domain.claudeloop.models.deny_tool_command import DenyToolCommand
from vibey.domain.claudeloop.models.prompt_now_command import PromptNowCommand
from vibey.domain.claudeloop.models.resource_mutate_command import ResourceMutateCommand
from vibey.domain.claudeloop.models.response_retry_command import ResponseRetryCommand
from vibey.domain.claudeloop.models.set_cwd_command import SetCwdCommand
from vibey.domain.claudeloop.models.set_permission_mode_command import SetPermissionModeCommand
from vibey.domain.claudeloop.models.slash_command import SlashCommand
from vibey.domain.claudeloop.models.stop_command import StopCommand
from vibey.domain.claudeloop.services.control import Control
from vibey.domain.claudeloop.services.parsed_slash import ParsedSlash
from vibey.domain.claudeloop.services.permission import Permission


def test_permission_mode_default_maps_to_bypass() -> None:
    assert (
        Permission.to_sdk_permission_mode(Permission.parse_user_permission_mode("bypass"))
        == "bypassPermissions"
    )


def test_permission_mode_manual_is_sdk_default() -> None:
    assert (
        Permission.to_sdk_permission_mode(Permission.parse_user_permission_mode("manual"))
        == "default"
    )


def test_permission_mode_aliases() -> None:
    assert Permission.parse_user_permission_mode("accept_edits") == "accept-edits"
    assert Permission.parse_user_permission_mode("AcceptEdits") == "accept-edits"


def test_invalid_permission_mode() -> None:
    with pytest.raises(ValueError):
        Permission.parse_user_permission_mode("escalate")


def test_slash_allowlist() -> None:
    parsed = ParsedSlash.parse_slash("/help")
    assert parsed.name == "help"
    assert "Execute the /help command" in ParsedSlash.slash_to_prompt(parsed)


def test_slash_unknown_rejected() -> None:
    with pytest.raises(ValueError):
        ParsedSlash.parse_slash("/rm -rf /")


def test_slash_requires_leading_slash() -> None:
    with pytest.raises(ValueError, match="must start with '/'"):
        ParsedSlash.parse_slash("help")


def test_slash_rejects_blank_body() -> None:
    with pytest.raises(ValueError, match="name must not be blank"):
        ParsedSlash.parse_slash("/   ")


def test_slash_to_prompt_includes_arguments() -> None:
    parsed = ParsedSlash.parse_slash("/model claude-opus")
    assert ParsedSlash.slash_to_prompt(parsed) == (
        "Execute the /model command with arguments: claude-opus"
    )


def test_stop_outranks_new_commands() -> None:
    result = Control.stop_outranks(
        [
            SetPermissionModeCommand(mode="plan"),
            SetCwdCommand(path="/tmp"),
            SlashCommand(text="/status"),
            StopCommand(),
            ResponseRetryCommand(),
        ]
    )
    assert result == [StopCommand()]


def test_latest_permission_and_cwd_win() -> None:
    result = Control.stop_outranks(
        [
            SetPermissionModeCommand(mode="plan"),
            SetPermissionModeCommand(mode="auto"),
            SetCwdCommand(path="/a"),
            SetCwdCommand(path="/b"),
            PromptNowCommand(text="x"),
        ]
    )
    assert SetPermissionModeCommand(mode="auto") in result
    assert SetCwdCommand(path="/b") in result
    assert PromptNowCommand(text="x") in result


def test_permission_sdk_roundtrip_and_dontask() -> None:
    assert Permission.to_sdk_permission_mode("plan") == "plan"
    assert Permission.to_sdk_permission_mode("auto") == "auto"
    assert Permission.to_sdk_permission_mode("accept-edits") == "acceptEdits"
    assert Permission.SDK_TO_USER["dontAsk"] == "manual"


def test_deny_and_resource_preserved_in_order() -> None:
    result = Control.stop_outranks(
        [
            ApproveToolCommand(request_id="a"),
            DenyToolCommand(request_id="b"),
            ResourceMutateCommand(action="add", kind="skill", value="s"),
            ResourceMutateCommand(action="rm", kind="skill", value="s"),
        ]
    )
    assert [type(c).__name__ for c in result] == [
        "ApproveToolCommand",
        "DenyToolCommand",
        "ResourceMutateCommand",
        "ResourceMutateCommand",
    ]
