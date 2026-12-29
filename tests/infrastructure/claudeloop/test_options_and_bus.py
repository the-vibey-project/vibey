# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path

import pytest
from claude_agent_sdk import ClaudeAgentOptions
from claude_agent_sdk._internal.transport.subprocess_cli import SubprocessCLITransport

from vibey.domain.claudeloop.models.capability_flag_conflict import CapabilityFlagConflict
from vibey.domain.claudeloop.services.applied_capabilities import AppliedCapabilities
from vibey.infrastructure.claudeloop.services.autonomy import Autonomy
from vibey.infrastructure.claudeloop.services.capability_options_overlay import (
    CapabilityOptionsOverlay,
)
from vibey.infrastructure.claudeloop.services.file_state_bus import FileStateBus
from vibey.infrastructure.claudeloop.services.interfaces.capability_options_overlay_interface import (
    CapabilityOptionsOverlayInterface,
)
from vibey.infrastructure.claudeloop.services.options import Options


def test_default_max_buffer_size_exceeds_sdk_1mb_floor() -> None:
    options = Options.build_turn_options(cwd="/tmp")
    assert options.max_buffer_size == Options.DEFAULT_MAX_BUFFER_SIZE
    assert Options.DEFAULT_MAX_BUFFER_SIZE > 1024 * 1024


def test_max_buffer_size_override() -> None:
    options = Options.build_turn_options(cwd="/tmp", max_buffer_size=2 * 1024 * 1024)
    assert options.max_buffer_size == 2 * 1024 * 1024


def test_effort_and_partial_messages_wired() -> None:
    options = Options.build_turn_options(
        cwd="/tmp",
        model="claude-sonnet-4-5",
        effort="medium",
        include_partial_messages=True,
    )
    assert options.model == "claude-sonnet-4-5"
    assert options.effort == "medium"
    assert options.include_partial_messages is True


def test_autonomy_prompt_warns_blocked_on_is_terminal() -> None:
    text = Autonomy.AUTONOMY_SYSTEM_PROMPT_FRAGMENT.lower()
    assert "blocked_on" in text
    assert "remaining_work" in text
    assert "null" in text


def test_every_turn_carries_the_singular_voice_contract() -> None:
    append = Options.build_turn_options(cwd="/tmp").system_prompt["append"]
    assert "Voice contract (mandatory, with no exceptions)" in append
    assert "never for yourself alone or in self-talk" in append


def test_resume_drops_session_id_without_fork() -> None:
    """Claude Code rejects --session-id with --resume unless --fork-session.

    claudeloop resume historically passed both (bookkeeping + SDK resume);
    only resume must reach ClaudeAgentOptions.
    """
    sid = "963044a8-322c-4655-b993-9c344e6ea82e"
    options = Options.build_turn_options(cwd="/tmp", session_id=sid, resume=sid)
    assert options.resume == sid
    assert options.session_id is None
    assert options.continue_conversation is False
    assert options.fork_session is False


def test_continue_conversation_drops_session_id_without_fork() -> None:
    sid = "963044a8-322c-4655-b993-9c344e6ea82e"
    options = Options.build_turn_options(cwd="/tmp", session_id=sid, continue_conversation=True)
    assert options.continue_conversation is True
    assert options.session_id is None
    assert options.resume is None


def test_fresh_session_may_pin_session_id() -> None:
    sid = "963044a8-322c-4655-b993-9c344e6ea82e"
    options = Options.build_turn_options(cwd="/tmp", session_id=sid)
    assert options.session_id == sid
    assert options.resume is None
    assert options.continue_conversation is False


def test_file_state_bus_publish_and_status(tmp_path: Path) -> None:
    status = tmp_path / "status.json"
    bus = tmp_path / "bus.jsonl"
    publisher = FileStateBus(status_path=status, bus_path=bus, run_id="r1")
    publisher.publish("phase.running", {"phase": "RUNNING", "attempt": 1, "status": "active"})
    assert status.is_file()
    text = status.read_text(encoding="utf-8")
    assert "RUNNING" in text
    assert "r1" in bus.read_text(encoding="utf-8")


def test_file_state_bus_when_bus_already_exists(tmp_path: Path) -> None:
    status = tmp_path / "status.json"
    bus = tmp_path / "bus.jsonl"
    bus.write_text("existing content\n", encoding="utf-8")
    publisher = FileStateBus(status_path=status, bus_path=bus, run_id="r2")
    publisher.publish("test.event", {"data": "value"})
    content = bus.read_text(encoding="utf-8")
    assert "existing content" in content
    assert "value" in content


def test_file_state_bus_atomic_write_cleanup_on_error(tmp_path: Path) -> None:
    import contextlib

    status = tmp_path / "status.json"
    bus = tmp_path / "bus.jsonl"
    publisher = FileStateBus(status_path=status, bus_path=bus, run_id="r3")
    # A directory where the status file belongs makes the final replace fail.
    status.mkdir()

    with contextlib.suppress(OSError):
        publisher.publish("test", {"data": "x"})

    # Verify no .status-* temp files are left behind
    temp_files = list(tmp_path.glob(".status-*"))
    assert len(temp_files) == 0


def test_build_turn_options_with_retry_watchdog() -> None:
    from vibey.infrastructure.claudeloop.services.options import Options

    opts = Options.build_turn_options(
        cwd="/tmp",
        retry_watchdog=True,
    )
    assert "CLAUDE_CODE_RETRY_WATCHDOG" in opts.env


def test_system_prompt_append_is_merged_after_autonomy_fragment() -> None:
    """A non-blank system_prompt_append is joined onto the autonomy fragment,
    not silently dropped."""
    options = Options.build_turn_options(cwd="/tmp", system_prompt_append="extra house rules")
    append = options.system_prompt["append"]
    assert Autonomy.AUTONOMY_SYSTEM_PROMPT_FRAGMENT in append
    assert "extra house rules" in append


def test_blank_system_prompt_append_is_not_merged() -> None:
    """Whitespace-only append adds nothing after the mandatory base fragments."""
    options = Options.build_turn_options(cwd="/tmp", system_prompt_append="   ")
    append = options.system_prompt["append"]
    assert append.endswith(Autonomy.AUTONOMY_SYSTEM_PROMPT_FRAGMENT)
    assert not append.endswith("   ")


def test_marketplace_style_plugin_name_becomes_local_config() -> None:
    """A plugin name with no path markers (no leading '/', '.', or an
    embedded '/') still resolves to a local SdkPluginConfig — same shape as
    a path-like plugin, just reached via the other branch."""
    options = Options.build_turn_options(cwd="/tmp", plugins=["marketplace-plugin"])
    assert options.plugins == [{"type": "local", "path": "marketplace-plugin"}]


def test_allowed_tools_are_wired_into_options() -> None:
    options = Options.build_turn_options(cwd="/tmp", allowed_tools=["Bash", "Read"])
    assert options.allowed_tools == ["Bash", "Read"]


def test_empty_allowed_tools_are_not_wired_into_options() -> None:
    options = Options.build_turn_options(cwd="/tmp", allowed_tools=[])
    assert options.allowed_tools == []


def test_probe_options_without_model_omits_model_kwarg() -> None:
    from vibey.infrastructure.claudeloop.services.options import Options

    options = Options.build_probe_options(cwd="/tmp")
    assert options.model is None


# --- backend overlay: applied to the turn AND the probe ---

_LOCAL_ENV = {
    "ANTHROPIC_BASE_URL": "http://127.0.0.1:11434",
    "ANTHROPIC_AUTH_TOKEN": "ollama",
    "ANTHROPIC_API_KEY": "",
}


def test_turn_options_merge_the_backend_overlay_over_the_defaults() -> None:
    options = Options.build_turn_options(
        cwd="/tmp",
        retry_watchdog=True,
        env={**_LOCAL_ENV, "CLAUDE_CODE_MAX_RETRIES": "2"},
    )
    assert options.env["ANTHROPIC_BASE_URL"] == "http://127.0.0.1:11434"
    assert options.env["ANTHROPIC_API_KEY"] == ""
    assert options.env["CLAUDE_CODE_RETRY_WATCHDOG"] == "1"
    # The overlay is applied last, so a profile can retune a default.
    assert options.env["CLAUDE_CODE_MAX_RETRIES"] == "2"


def test_turn_options_without_an_overlay_keep_the_anthropic_defaults() -> None:
    options = Options.build_turn_options(cwd="/tmp")
    assert options.env == {"CLAUDE_CODE_MAX_RETRIES": "10"}
    assert options.cli_path is None


def test_turn_options_carry_a_profile_cli_path() -> None:
    assert Options.build_turn_options(cwd="/tmp", cli_path="/opt/claude").cli_path == "/opt/claude"


def test_probe_options_carry_the_same_backend() -> None:
    """Without the overlay a probe would re-check capacity on Anthropic while the
    run itself talks to a local server."""
    from vibey.infrastructure.claudeloop.services.options import Options

    options = Options.build_probe_options(cwd="/tmp", env=_LOCAL_ENV, cli_path="/opt/claude")
    assert options.env == _LOCAL_ENV
    assert options.cli_path == "/opt/claude"


def test_probe_options_without_an_overlay_set_no_env() -> None:
    from vibey.infrastructure.claudeloop.services.options import Options

    options = Options.build_probe_options(cwd="/tmp")
    assert options.env == {}
    assert options.cli_path is None


def test_a_lane_with_nothing_named_is_not_narrowed() -> None:
    """vibey names no skill, plugin or connector, so a lane has what the SDK and the CLI load
    by default: with `skills` and `setting_sources` left unset every discovered skill and every
    user, project and local setting (and so the plugins and MCP servers they enable) is
    loaded. Naming skills would narrow that to the list and to user and project settings, so
    nothing here may set any of these without a reason."""
    options = Options.build_turn_options(cwd="/tmp")
    assert options.skills is None
    assert options.setting_sources is None
    assert not options.plugins
    assert not options.mcp_servers
    assert options.strict_mcp_config is False
    assert not options.allowed_tools
    assert not options.disallowed_tools
    assert options.tools is None


# -- a locked capability snapshot (SP-LOOPS Phase 4, Task 4; R4, R5, R6, R12) ---------------------

_SNAPSHOT_PLUGINS = ("/runs/r1/plugins/alpha", "/runs/r1/plugins/beta")


def _applied(**overrides: object) -> AppliedCapabilities:
    values: dict[str, object] = {
        "digest": "sha256:" + "0f" * 32,
        "plugin_dirs": _SNAPSHOT_PLUGINS,
        "skills": ("alpha:review", "beta:ship"),
        "mcp_servers": {"docs": {"type": "http", "url": "https://example.invalid/mcp"}},
        "disallowed_tools": AppliedCapabilities.CLAUDE_BUILTIN_WEB_TOOLS,
        "add_dirs": ("/inputs/one",),
        "system_prompt_append": "",
        "notices": (),
    }
    values.update(overrides)
    return AppliedCapabilities(**values)  # type: ignore[arg-type]


def _command(options: ClaudeAgentOptions) -> list[str]:
    """The child's argv, as the SDK builds it: the last point before Claude Code starts. It reaches
    a private SDK method on purpose (pinned by uv.lock), so a rename fails here loudly."""
    return SubprocessCLITransport(prompt="", options=options)._build_command()


def _flag_values(command: list[str], flag: str) -> list[str]:
    """The values a flag carries in the argv, in either form the SDK has emitted: the flag and its
    value as two tokens (0.2.152), or ``flag=value`` as one token (0.2.200). The value is the same."""
    values: list[str] = []
    for index, token in enumerate(command):
        if token == flag and index + 1 < len(command):
            values.append(command[index + 1])
        elif token.startswith(f"{flag}="):
            values.append(token[len(flag) + 1 :])
    return values


def test_the_overlay_satisfies_its_interface() -> None:
    assert isinstance(CapabilityOptionsOverlay(), CapabilityOptionsOverlayInterface)


def test_snapshot_options_set_empty_setting_sources_and_strict_mcp() -> None:
    options = Options.build_turn_options(cwd="/tmp", applied=_applied())
    assert options.setting_sources == []
    assert options.strict_mcp_config is True


def test_the_cli_command_carries_empty_setting_sources_strict_mcp_and_the_disallow_list() -> None:
    options = Options.build_turn_options(cwd="/tmp", applied=_applied(), cli_path="/fake/claude")
    command = _command(options)
    assert "--setting-sources=" in command
    assert "--strict-mcp-config" in command
    assert _flag_values(command, "--disallowedTools") == ["WebSearch,WebFetch"]
    plugin_dirs = _flag_values(command, "--plugin-dir")
    assert plugin_dirs == list(_SNAPSHOT_PLUGINS)


def test_skills_are_the_catalog_qualified_names_and_an_empty_catalog_is_skills_off() -> None:
    options = Options.build_turn_options(cwd="/tmp", applied=_applied(), cli_path="/fake/claude")
    assert options.skills == ["alpha:review", "beta:ship"]
    command = _command(options)
    allowed = _flag_values(command, "--allowedTools")[0]
    assert allowed.split(",") == ["Skill(alpha:review)", "Skill(beta:ship)"]

    off = Options.build_turn_options(
        cwd="/tmp", applied=_applied(skills=()), cli_path="/fake/claude"
    )
    assert off.skills == []
    command = _command(off)
    assert "--allowedTools" not in command
    assert "--setting-sources=" in command


def test_websearch_is_never_both_allowed_and_disallowed() -> None:
    options = Options.build_turn_options(
        cwd="/tmp",
        applied=_applied(skills=()),
        allowed_tools=["WebSearch", "Bash", "WebFetch(domain:example.invalid)"],
        cli_path="/fake/claude",
    )
    assert options.allowed_tools == ["Bash"]
    assert options.disallowed_tools == ["WebSearch", "WebFetch"]
    command = _command(options)
    assert _flag_values(command, "--allowedTools") == ["Bash"]


def test_the_web_tools_stay_allowed_when_the_snapshot_leaves_them_on() -> None:
    options = Options.build_turn_options(
        cwd="/tmp",
        applied=_applied(skills=(), disallowed_tools=()),
        allowed_tools=["WebSearch"],
    )
    assert options.allowed_tools == ["WebSearch"]
    assert options.disallowed_tools == []


def test_the_sessions_own_resources_follow_the_snapshots() -> None:
    options = Options.build_turn_options(
        cwd="/tmp",
        applied=_applied(),
        plugins=["/mine/plugin", _SNAPSHOT_PLUGINS[0]],
        skills=["mine:skill", "alpha:review"],
        mcp_servers={"mine": {"type": "http", "url": "https://mine.invalid"}},
        add_dirs=["/mine/folder", "/inputs/one"],
    )
    assert options.plugins == [
        {"type": "local", "path": _SNAPSHOT_PLUGINS[0]},
        {"type": "local", "path": _SNAPSHOT_PLUGINS[1]},
        {"type": "local", "path": "/mine/plugin"},
    ]
    assert options.skills == ["alpha:review", "beta:ship", "mine:skill"]
    assert isinstance(options.mcp_servers, dict)
    assert list(options.mcp_servers) == ["docs", "mine"]
    assert options.add_dirs == [Path("/inputs/one"), Path("/mine/folder")]


def test_a_session_skills_all_does_not_widen_the_snapshots_skills() -> None:
    kwargs = CapabilityOptionsOverlay().apply({"skills": "all"}, _applied())
    assert kwargs["skills"] == ["alpha:review", "beta:ship"]


def test_an_mcp_name_in_both_is_refused() -> None:
    with pytest.raises(CapabilityFlagConflict, match="'docs'"):
        Options.build_turn_options(
            cwd="/tmp",
            applied=_applied(),
            mcp_servers={"docs": {"type": "http", "url": "https://other.invalid"}},
        )


def test_the_overlay_never_changes_the_kwargs_it_was_given() -> None:
    given: dict[str, object] = {"allowed_tools": ["WebSearch"], "plugins": []}
    CapabilityOptionsOverlay().apply(given, _applied())
    assert given == {"allowed_tools": ["WebSearch"], "plugins": []}


def test_strict_mcp_is_off_unless_asked_and_always_on_for_the_probe() -> None:
    assert Options.build_turn_options(cwd="/tmp").strict_mcp_config is False
    assert Options.build_turn_options(cwd="/tmp", strict_mcp=True).strict_mcp_config is True
    assert Options.build_probe_options(cwd="/tmp").strict_mcp_config is True
