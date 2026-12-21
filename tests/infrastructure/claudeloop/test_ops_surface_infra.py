# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path

import pytest

from vibey.bootstrap.claudeloop.services.bootstrap_ops import BootstrapOps
from vibey.domain.claudeloop.models.approve_tool_command import ApproveToolCommand
from vibey.domain.claudeloop.models.deny_tool_command import DenyToolCommand
from vibey.domain.claudeloop.models.prompt_deferred_command import PromptDeferredCommand
from vibey.domain.claudeloop.models.prompt_now_command import PromptNowCommand
from vibey.domain.claudeloop.models.resource_mutate_command import ResourceMutateCommand
from vibey.domain.claudeloop.models.response_feedback_command import ResponseFeedbackCommand
from vibey.domain.claudeloop.models.response_retry_command import ResponseRetryCommand
from vibey.domain.claudeloop.models.set_cwd_command import SetCwdCommand
from vibey.domain.claudeloop.models.set_effort_command import SetEffortCommand
from vibey.domain.claudeloop.models.set_model_command import SetModelCommand
from vibey.domain.claudeloop.models.set_permission_mode_command import SetPermissionModeCommand
from vibey.domain.claudeloop.models.set_preset_command import SetPresetCommand
from vibey.domain.claudeloop.models.slash_command import SlashCommand
from vibey.domain.claudeloop.models.stop_command import StopCommand
from vibey.infrastructure.claudeloop.repositories.run_resource_store import RunResourceStore
from vibey.infrastructure.claudeloop.services.file_run_control import FileRunControl
from vibey.infrastructure.claudeloop.services.imported_issue import ImportedIssue
from vibey.infrastructure.claudeloop.services.options import Options
from vibey.infrastructure.claudeloop.services.resource_port_adapter import ResourcePortAdapter
from vibey.infrastructure.claudeloop.services.run_directory import RunDirectory
from vibey.infrastructure.claudeloop.services.rundir import Rundir


@pytest.mark.parametrize(
    "command",
    [
        StopCommand(),
        PromptNowCommand(text="now"),
        PromptDeferredCommand(text="later"),
        SetModelCommand(model="high"),
        SetEffortCommand(effort="max"),
        SetPresetCommand(preset="low"),
        SetPermissionModeCommand(mode="manual"),
        SetCwdCommand(path="/tmp/work"),
        SlashCommand(text="/status"),
        ApproveToolCommand(request_id="r1"),
        DenyToolCommand(request_id="r2", reason="nope"),
        ResourceMutateCommand(action="add", kind="skill", value="s1"),
        ResponseFeedbackCommand(verdict="bad", note="x"),
        ResponseRetryCommand(),
    ],
)
def test_file_run_control_roundtrip_all_commands(tmp_path: Path, command: object) -> None:
    inbox = FileRunControl(tmp_path / "inbox")
    inbox.enqueue(command)  # type: ignore[arg-type]
    got = inbox.poll()
    assert len(got) == 1
    assert type(got[0]) is type(command)
    assert got[0] == command


def test_options_can_use_tool_only_for_manual() -> None:
    async def _cb(name: str, tool_input: dict, ctx: object) -> object:  # noqa: ANN001
        del name, tool_input, ctx
        raise AssertionError("unused")

    bypass = Options.build_turn_options(cwd="/tmp", permission_mode="bypass", can_use_tool=_cb)
    assert bypass.can_use_tool is None
    manual = Options.build_turn_options(cwd="/tmp", permission_mode="manual", can_use_tool=_cb)
    assert manual.can_use_tool is _cb
    assert manual.permission_mode == "default"


def test_parse_github_refs() -> None:
    assert ImportedIssue.parse_issue_ref("acme/widgets#42") == ("acme", "widgets", 42)
    with pytest.raises(ValueError):
        ImportedIssue.parse_issue_ref("not-an-issue")
    assert ImportedIssue.parse_repo_ref("acme/widgets@main") == ("acme", "widgets", "main")
    assert ImportedIssue.parse_repo_ref("acme/widgets") == ("acme", "widgets", None)
    with pytest.raises(ValueError):
        ImportedIssue.parse_repo_ref("solo")


def test_materialize_issue_attachment(tmp_path: Path) -> None:
    issue = ImportedIssue(
        owner="o",
        repo="r",
        number=1,
        title="T",
        body="Body",
        url="https://github.com/o/r/issues/1",
    )
    path = ImportedIssue.materialize_issue_attachment(issue, tmp_path)
    assert path.is_file()
    assert "Body" in path.read_text(encoding="utf-8")


def test_resource_port_adapter_mutate_paths(tmp_path: Path) -> None:
    store = RunResourceStore(tmp_path / "resources")
    adapter = ResourcePortAdapter(store)
    src = tmp_path / "a.txt"
    src.write_text("x", encoding="utf-8")
    adapter.apply_mutate(action="add", kind="attachment", value=str(src))
    adapter.apply_mutate(action="add", kind="folder", value=str(tmp_path))
    adapter.apply_mutate(action="add", kind="skill", value="sk")
    adapter.apply_mutate(action="add", kind="plugin", value="/plugins/p")
    adapter.apply_mutate(
        action="set",
        kind="connector",
        value='{"command":"echo"}',
        name="echo",
    )
    adapter.apply_mutate(action="add", kind="github", value="o/r@main")
    adapter.apply_mutate(action="set", kind="memory", value="remember this", name="prefs")
    adapter.apply_mutate(action="add", kind="web-search", value="on")
    adapter.apply_mutate(action="add", kind="research", value="what is x")
    payload = adapter.gateway_payload()
    assert payload["skills"] == ["sk"]
    assert payload["plugins"] == ["/plugins/p"]
    assert payload["mcp_servers"]
    assert "WebSearch" in (payload.get("allowed_tools") or [])
    assert "remember this" in (payload.get("system_prompt_append") or "")
    adapter.apply_mutate(action="rm", kind="skill", value="sk")
    adapter.apply_mutate(action="rm", kind="attachment", value="a.txt")
    assert "a.txt" not in store.snapshot().attachments


def test_bootstrap_ops_enqueue_and_memory(tmp_path: Path) -> None:
    run_dir = RunDirectory.create(Rundir.runs_root_for(tmp_path), cwd=tmp_path)
    run_id = run_dir.read_meta().run_id
    assert (
        BootstrapOps.enqueue_permission_mode(tmp_path, "plan", run_id=run_id).command_type
        == "set_permission_mode"
    )
    assert (
        BootstrapOps.enqueue_cwd(tmp_path, str(tmp_path), run_id=run_id).command_type == "set_cwd"
    )
    assert BootstrapOps.enqueue_slash(tmp_path, "/status", run_id=run_id).command_type == "slash"
    assert (
        BootstrapOps.enqueue_tool_decision(
            tmp_path, "rid", allow=False, reason="x", run_id=run_id
        ).command_type
        == "deny_tool"
    )
    assert (
        BootstrapOps.enqueue_resource(
            tmp_path, action="add", kind="skill", value="s", run_id=run_id
        ).command_type
        == "resource_mutate"
    )
    assert (
        BootstrapOps.enqueue_response_feedback(
            tmp_path, "good", note="n", run_id=run_id
        ).command_type
        == "response_feedback"
    )
    assert (
        BootstrapOps.enqueue_response_retry(tmp_path, run_id=run_id).command_type
        == "response_retry"
    )
    BootstrapOps.memory_set(tmp_path, "note", "hello", run_id=run_id)
    assert BootstrapOps.memory_get(tmp_path, "note", run_id=run_id) == "hello"
    assert BootstrapOps.memory_list(tmp_path, run_id=run_id)
    BootstrapOps.memory_rm(tmp_path, "note", run_id=run_id)
    art = tmp_path / "out.txt"
    art.write_text("z", encoding="utf-8")
    BootstrapOps.artifact_put(tmp_path, "out.txt", art, run_id=run_id)
    assert "out.txt" in BootstrapOps.artifact_list(tmp_path, run_id=run_id)
    BootstrapOps.chat_pin(tmp_path, "sess-1")
    BootstrapOps.chat_rename(tmp_path, "sess-1", "Alias")
    shared = BootstrapOps.chat_share(tmp_path, "sess-1")
    assert "bundle_path" in shared
    assert BootstrapOps.chat_show(tmp_path, "sess-1")["pinned"] is True


# --- live-run guards on a local backend (the run's meta records its backend) ---


def _local_run(tmp_path: Path, backend: str | None) -> str:
    directory = RunDirectory.create(Rundir.runs_root_for(tmp_path), cwd=tmp_path, run_id="live")
    if backend is not None:
        directory.update_meta(backend=backend)
    return "live"


def test_switching_a_local_run_to_a_claude_model_is_refused(tmp_path: Path) -> None:
    run_id = _local_run(tmp_path, "local:http://127.0.0.1:11434")
    with pytest.raises(ValueError, match="does not serve the Anthropic model"):
        BootstrapOps.enqueue_model(tmp_path, "claude-opus-4-6", run_id=run_id)
    assert BootstrapOps.enqueue_model(tmp_path, "high", run_id=run_id).command_type == ("set_model")


@pytest.mark.parametrize("kind", ["web-search", "research", " Web-Search "])
def test_server_side_tools_are_refused_on_a_local_run(tmp_path: Path, kind: str) -> None:
    run_id = _local_run(tmp_path, "local:http://127.0.0.1:11434")
    with pytest.raises(ValueError, match="server-side tools"):
        BootstrapOps.enqueue_resource(tmp_path, action="add", kind=kind, value="q", run_id=run_id)


def test_removing_a_server_side_tool_is_always_allowed(tmp_path: Path) -> None:
    run_id = _local_run(tmp_path, "local:http://127.0.0.1:11434")
    result = BootstrapOps.enqueue_resource(
        tmp_path, action="rm", kind="web-search", value="", run_id=run_id
    )
    assert result.command_type == "resource_mutate"


@pytest.mark.parametrize("backend", ["anthropic", None])
def test_anthropic_and_legacy_runs_are_not_guarded(tmp_path: Path, backend: str | None) -> None:
    run_id = _local_run(tmp_path, backend)
    assert BootstrapOps.enqueue_model(tmp_path, "claude-opus-4-6", run_id=run_id).command_type
    assert BootstrapOps.enqueue_resource(
        tmp_path, action="add", kind="web-search", value="q", run_id=run_id
    ).command_type
