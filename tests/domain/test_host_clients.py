# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Unit tests for the pure `vibey connect` planner and config merger (ADR-0100)."""

from __future__ import annotations

import dataclasses
import json
import tomllib
from typing import Any

import pytest

from vibey.domain.engine.models.connect_plan_item import ConnectPlanItem
from vibey.domain.engine.models.host_client_error import HostClientError
from vibey.domain.engine.services.client_homes import ClientHomes
from vibey.domain.engine.services.host_client_spec import HostClientSpec
from vibey.domain.engine.services.host_clients import HostClients
from vibey.domain.engine.services.interfaces.host_clients_interface import HostClientsInterface
from vibey.domain.engine.services.mcp_launch_command import McpLaunchCommand


def test_catalog_satisfies_interface_and_lists_all_clients() -> None:
    assert isinstance(HostClients.host_client_catalog(), HostClientsInterface)
    assert HostClients.host_client_catalog().all() == HostClients.host_clients()
    assert [c.client_id for c in HostClients.host_clients()] == [
        "claude_code",
        "claude_desktop",
        "codex",
        "cursor",
        "vscode",
        "gemini_cli",
        "zed",
    ]


def test_by_id_and_resolve_clients_handle_normalization_dedup_and_unknowns() -> None:
    assert HostClients.host_client_catalog().by_id("  Claude-Code ") is not None
    assert HostClients.host_client_catalog().by_id("unknown") is None

    assert HostClients.host_client_catalog().resolve_clients(None) == HostClients.host_clients()
    assert HostClients.host_client_catalog().resolve_clients([]) == HostClients.host_clients()

    subset = HostClients.host_client_catalog().resolve_clients(["codex", "claude-code", "codex"])
    assert [c.client_id for c in subset] == ["codex", "claude_code"]

    with pytest.raises(HostClientError, match="unknown client 'bogus'"):
        HostClients.host_client_catalog().resolve_clients(["bogus"])


def test_resolve_launch_prefers_absolute_vibey_and_falls_back_to_python() -> None:
    direct = HostClients.host_client_catalog().resolve_launch(
        which_vibey="/opt/homebrew/bin/vibey",
        python_executable="/usr/bin/python3",
    )
    assert direct == McpLaunchCommand(command="/opt/homebrew/bin/vibey", args=("mcp",))
    assert direct.display() == "/opt/homebrew/bin/vibey mcp"

    fallback = HostClients.host_client_catalog().resolve_launch(
        which_vibey="   ",
        python_executable="/venv/bin/python3",
    )
    assert fallback == McpLaunchCommand(
        command="/venv/bin/python3",
        args=("-c", HostClients.PYTHON_FALLBACK_CODE),
    )


def test_config_paths_across_platforms() -> None:
    by_id = {c.client_id: c for c in HostClients.host_clients()}
    assert (
        by_id["claude_code"].config_path(
            home_dir="/Users/alice/", project_dir="/repo/", platform="darwin"
        )
        == "/repo/.mcp.json"
    )
    assert (
        by_id["claude_desktop"].config_path(
            home_dir="/Users/alice", project_dir="/repo", platform="darwin"
        )
        == "/Users/alice/Library/Application Support/Claude/claude_desktop_config.json"
    )
    assert (
        by_id["claude_desktop"].config_path(
            home_dir="/home/alice", project_dir="/repo", platform="linux"
        )
        == "/home/alice/.config/Claude/claude_desktop_config.json"
    )
    assert (
        by_id["codex"].config_path(home_dir="/Users/alice", project_dir="/repo", platform="darwin")
        == "/Users/alice/.codex/config.toml"
    )
    assert (
        by_id["cursor"].config_path(home_dir="/Users/alice", project_dir="/repo", platform="darwin")
        == "/Users/alice/.cursor/mcp.json"
    )
    assert (
        by_id["vscode"].config_path(home_dir="/Users/alice", project_dir="/repo", platform="darwin")
        == "/repo/.vscode/mcp.json"
    )
    assert (
        by_id["gemini_cli"].config_path(
            home_dir="/Users/alice", project_dir="/repo", platform="darwin"
        )
        == "/Users/alice/.gemini/settings.json"
    )


def test_plan_one_json_create_merge_and_idempotency() -> None:
    launch = McpLaunchCommand(command="/usr/local/bin/vibey", args=("mcp",))
    vscode = HostClients.host_client_catalog().by_id("vscode")
    assert vscode is not None

    # 1. Create from None
    created = HostClients.host_client_catalog().plan_one(
        vscode,
        home_dir="/Users/alice",
        project_dir="/repo",
        platform="darwin",
        launch=launch,
        existing_content=None,
    )
    assert created.action == "create"
    assert created.backup_path is None
    doc = json.loads(created.new_content)
    assert doc == {
        "servers": {
            "vibey": {
                "type": "stdio",
                "command": "/usr/local/bin/vibey",
                "args": ["mcp"],
            }
        }
    }

    # 2. Re-running on exact content -> unchanged
    unchanged = HostClients.host_client_catalog().plan_one(
        vscode,
        home_dir="/Users/alice",
        project_dir="/repo",
        platform="darwin",
        launch=launch,
        existing_content=created.new_content,
    )
    assert unchanged.action == "unchanged"
    assert unchanged.backup_path is None

    # 3. Merge into existing file with sibling server and blank existing content
    claude_code = HostClients.host_client_catalog().by_id("claude_code")
    assert claude_code is not None
    updated = HostClients.host_client_catalog().plan_one(
        claude_code,
        home_dir="/Users/alice",
        project_dir="/repo",
        platform="darwin",
        launch=launch,
        existing_content='{"otherKey": 1, "mcpServers": {"github": {"command": "gh"}}}',
    )
    assert updated.action == "update"
    assert updated.backup_path == "/repo/.mcp.json.vibey.bak"
    merged_doc = json.loads(updated.new_content)
    assert merged_doc["otherKey"] == 1
    assert merged_doc["mcpServers"]["github"] == {"command": "gh"}
    assert merged_doc["mcpServers"]["vibey"] == {
        "command": "/usr/local/bin/vibey",
        "args": ["mcp"],
    }


def test_plan_one_toml_create_merge_replace_and_idempotency() -> None:
    launch = McpLaunchCommand(command="/usr/local/bin/vibey", args=("mcp",))
    codex = HostClients.host_client_catalog().by_id("codex")
    assert codex is not None

    # 1. Create from None
    created = HostClients.host_client_catalog().plan_one(
        codex,
        home_dir="/Users/alice",
        project_dir="/repo",
        platform="darwin",
        launch=launch,
        existing_content=None,
    )
    assert created.action == "create"
    assert tomllib.loads(created.new_content) == {
        "mcp_servers": {"vibey": {"command": "/usr/local/bin/vibey", "args": ["mcp"]}}
    }

    # 2. Unchanged when already matching
    unchanged = HostClients.host_client_catalog().plan_one(
        codex,
        home_dir="/Users/alice",
        project_dir="/repo",
        platform="darwin",
        launch=launch,
        existing_content=created.new_content,
    )
    assert unchanged.action == "unchanged"

    # 3. Append to existing TOML with other settings
    appended = HostClients.host_client_catalog().plan_one(
        codex,
        home_dir="/Users/alice",
        project_dir="/repo",
        platform="darwin",
        launch=launch,
        existing_content='model = "o3"\n\n[mcp_servers.other]\ncommand = "other"\n',
    )
    assert appended.action == "update"
    parsed_appended = tomllib.loads(appended.new_content)
    assert parsed_appended["model"] == "o3"
    assert parsed_appended["mcp_servers"]["other"]["command"] == "other"
    assert parsed_appended["mcp_servers"]["vibey"]["command"] == "/usr/local/bin/vibey"

    # 4. Replace outdated [mcp_servers.vibey] section followed by another section
    outdated = (
        "[mcp_servers.vibey]\n"
        'command = "/old/vibey"\n'
        'args = ["mcp"]\n\n'
        "[mcp_servers.other]\n"
        'command = "other"\n'
    )
    replaced = HostClients.host_client_catalog().plan_one(
        codex,
        home_dir="/Users/alice",
        project_dir="/repo",
        platform="darwin",
        launch=launch,
        existing_content=outdated,
    )
    assert replaced.action == "update"
    parsed_replaced = tomllib.loads(replaced.new_content)
    assert parsed_replaced["mcp_servers"]["vibey"]["command"] == "/usr/local/bin/vibey"
    assert parsed_replaced["mcp_servers"]["other"]["command"] == "other"

    # 5. Replace outdated [mcp_servers.vibey] at EOF without trailing newline
    outdated_eof = '[mcp_servers.vibey]\ncommand = "/old/vibey"\nargs = ["mcp"]'
    replaced_eof = HostClients.host_client_catalog().plan_one(
        codex,
        home_dir="/Users/alice",
        project_dir="/repo",
        platform="darwin",
        launch=launch,
        existing_content=outdated_eof,
    )
    assert replaced_eof.new_content.endswith("\n")

    # 6. Append to existing TOML that has no mcp_servers table at all
    no_mcp_table = HostClients.host_client_catalog().plan_one(
        codex,
        home_dir="/Users/alice",
        project_dir="/repo",
        platform="darwin",
        launch=launch,
        existing_content='model = "o3"\n',
    )
    assert no_mcp_table.action == "update"
    assert (
        tomllib.loads(no_mcp_table.new_content)["mcp_servers"]["vibey"]["command"]
        == "/usr/local/bin/vibey"
    )


@pytest.mark.parametrize(
    ("client_id", "content", "match"),
    [
        ("claude_code", "{bad json", "invalid JSON"),
        ("claude_code", "[1, 2, 3]", "expected a top-level JSON object"),
        ("claude_code", '{"mcpServers": "not-an-object"}', "'mcpServers' must be a JSON object"),
        ("codex", "invalid = [toml", "invalid TOML"),
        ("codex", 'mcp_servers = "not-a-table"\n', "'mcp_servers' must be a TOML table"),
    ],
)
def test_plan_one_rejects_corrupt_existing_files(client_id: str, content: str, match: str) -> None:
    spec = HostClients().by_id(client_id)
    assert spec is not None
    launch = McpLaunchCommand(command="vibey", args=("mcp",))
    with pytest.raises(HostClientError, match=match):
        HostClients().plan_one(
            spec,
            home_dir="/Users/alice",
            project_dir="/repo",
            platform="darwin",
            launch=launch,
            existing_content=content,
        )


# ------------------------------------------------------------------ Zed, an ACP agent server


ZED_LAUNCH = McpLaunchCommand(command="/usr/local/bin/vibey", args=("acp",))
ZED_ENTRY = {"type": "custom", "command": "/usr/local/bin/vibey", "args": ["acp"], "env": {}}


def _zed_plan(existing: str | None, launch: McpLaunchCommand = ZED_LAUNCH):
    zed = HostClients.host_client_catalog().by_id("zed")
    assert zed is not None
    return HostClients.host_client_catalog().plan_one(
        zed,
        home_dir="/home/alice",
        project_dir="/repo",
        platform="linux",
        launch=launch,
        existing_content=existing,
    )


def test_zed_is_a_user_scope_acp_client_whose_settings_live_in_dot_config_on_both_platforms() -> (
    None
):
    zed = HostClients.host_client_catalog().by_id("zed")
    assert zed is not None
    assert (zed.protocol, zed.entry_type, zed.scope, zed.root_key) == (
        "acp",
        "custom",
        "user",
        "agent_servers",
    )
    for platform, home in (("darwin", "/Users/alice"), ("linux", "/home/alice")):
        assert (
            zed.config_path(home_dir=home, project_dir="/repo", platform=platform)
            == f"{home}/.config/zed/settings.json"
        )
    assert all(
        spec.protocol == "mcp" for spec in HostClients.host_clients() if spec.client_id != "zed"
    )


def test_zed_entry_is_a_custom_agent_server_running_vibey_acp() -> None:
    item = _zed_plan(None)
    assert item.action == "create"
    doc = json.loads(item.new_content)
    assert doc["agent_servers"]["vibey"] == ZED_ENTRY


def test_zed_keeps_other_settings_and_other_agent_servers() -> None:
    existing = json.dumps(
        {
            "theme": "One Dark",
            "agent_servers": {"Other": {"type": "custom", "command": "node", "args": []}},
        }
    )
    item = _zed_plan(existing)
    assert item.action == "update"
    assert item.backup_path == "/home/alice/.config/zed/settings.json.vibey.bak"
    doc = json.loads(item.new_content)
    assert doc["theme"] == "One Dark"
    assert doc["agent_servers"]["Other"] == {"type": "custom", "command": "node", "args": []}
    assert doc["agent_servers"]["vibey"] == ZED_ENTRY
    assert _zed_plan(item.new_content).action == "unchanged"


COMMENTED_ZED = """// Zed settings
//
// For information on how to configure Zed, see https://zed.dev/docs/configuring-zed
{
  "theme": "One Dark", // the theme
  /* a block comment */
  "buffer_font_size": 15,
}
"""


def test_commented_zed_settings_are_refused_with_the_snippet_and_not_rewritten() -> None:
    with pytest.raises(HostClientError, match=r'"args": \["acp"\]') as refused:
        _zed_plan(COMMENTED_ZED)
    message = str(refused.value)
    snippet = (
        '"agent_servers": {"vibey": {"type": "custom", "command": "/usr/local/bin/vibey", '
        '"args": ["acp"], "env": {}}}'
    )
    assert message.endswith(snippet)
    assert "/home/alice/.config/zed/settings.json" in message


def test_a_commented_zed_file_that_already_carries_the_entry_is_left_unchanged() -> None:
    by_hand = COMMENTED_ZED.replace(
        '"buffer_font_size": 15,',
        '"buffer_font_size": 15,\n  "agent_servers": { // pasted\n'
        '    "vibey": {"type": "custom", "command": "/usr/local/bin/vibey",'
        ' "args": ["acp"], "env": {},},\n  },',
    )
    item = _zed_plan(by_hand)
    assert item.action == "unchanged"
    assert item.new_content == by_hand


def test_a_commented_file_whose_entry_differs_is_still_refused_never_rewritten() -> None:
    by_hand = COMMENTED_ZED.replace(
        '"buffer_font_size": 15,',
        '"agent_servers": {"vibey": {"type": "custom", "command": "vibey", "args": ["acp"]}},',
    )
    with pytest.raises(HostClientError, match="not strict JSON"):
        _zed_plan(by_hand)


def test_comment_markers_inside_strings_are_text_not_comments() -> None:
    lenient = '{"url": "https://zed.dev/docs", "q": "a \\" // b", "agent_servers": {"vibey": '
    lenient += json.dumps(ZED_ENTRY) + ",},}"
    assert _zed_plan(lenient).action == "unchanged"


@pytest.mark.parametrize(
    "content",
    [
        "// only a comment\n",
        '{"a": 1 /* never closed',
        '{"a": "never closed',
        "// x\n[1, 2]",
        '// x\n{"agent_servers": [],}',
    ],
)
def test_a_file_that_is_not_strict_json_and_holds_no_entry_is_refused(content: str) -> None:
    with pytest.raises(HostClientError, match=r'"agent_servers": \{"vibey"'):
        _zed_plan(content)


def test_an_mcp_client_with_invalid_json_ends_with_its_own_snippet() -> None:
    cursor = HostClients.host_client_catalog().by_id("cursor")
    assert cursor is not None
    launch = McpLaunchCommand(command="/usr/local/bin/vibey", args=("mcp",))
    with pytest.raises(HostClientError, match="invalid JSON") as refused:
        HostClients.host_client_catalog().plan_one(
            cursor,
            home_dir="/home/alice",
            project_dir="/repo",
            platform="linux",
            launch=launch,
            existing_content="{bad json",
        )
    assert str(refused.value).endswith(
        '"mcpServers": {"vibey": {"command": "/usr/local/bin/vibey", "args": ["mcp"]}}'
    )


def test_mcp_clients_still_launch_vibey_mcp() -> None:
    assert HostClients.host_client_catalog().resolve_launch(
        which_vibey="/usr/local/bin/vibey", python_executable="/usr/bin/python3"
    ) == McpLaunchCommand("/usr/local/bin/vibey", ("mcp",))
    assert HostClients.host_client_catalog().resolve_launch(
        which_vibey="/usr/local/bin/vibey", python_executable="/usr/bin/python3", protocol="mcp"
    ) == McpLaunchCommand("/usr/local/bin/vibey", ("mcp",))


def test_acp_clients_launch_vibey_acp_or_the_python_fallback_running_acp() -> None:
    assert HostClients.host_client_catalog().resolve_launch(
        which_vibey="/usr/local/bin/vibey", python_executable="/usr/bin/python3", protocol="acp"
    ) == McpLaunchCommand("/usr/local/bin/vibey", ("acp",))
    fallback = HostClients.host_client_catalog().resolve_launch(
        which_vibey=None, python_executable="/venv/bin/python3", protocol="acp"
    )
    assert fallback == McpLaunchCommand(
        "/venv/bin/python3",
        (
            "-c",
            "import sys; from vibey.cli.engine.controllers.main import Main; Main.run(['acp', *sys.argv[1:]])",
        ),
    )


def test_the_snippet_is_the_entry_connect_would_write() -> None:
    zed = HostClients.host_client_catalog().by_id("zed")
    vscode = HostClients.host_client_catalog().by_id("vscode")
    assert zed is not None and vscode is not None
    assert HostClients.host_client_catalog().snippet(zed, ZED_LAUNCH) == (
        '"agent_servers": {"vibey": {"type": "custom", "command": "/usr/local/bin/vibey", '
        '"args": ["acp"], "env": {}}}'
    )
    assert HostClients.host_client_catalog().snippet(
        vscode, McpLaunchCommand("/a b/vibey", ("mcp",))
    ) == ('"servers": {"vibey": {"type": "stdio", "command": "/a b/vibey", "args": ["mcp"]}}')


def test_each_client_names_the_folder_that_says_it_is_installed() -> None:
    by_id = {c.client_id: c for c in HostClients.host_clients()}

    def where(client_id: str, platform: str) -> str:
        return by_id[client_id].presence_path(home_dir="/h/", platform=platform)

    assert where("claude_code", "darwin") == "/h/.claude"
    assert where("vscode", "darwin") == "/h/Library/Application Support/Code"
    assert where("vscode", "linux") == "/h/.config/Code"
    assert where("zed", "darwin") == "/h/.config/zed"
    assert where("cursor", "linux") == "/h/.cursor"
    assert where("claude_desktop", "darwin") == "/h/Library/Application Support/Claude"


def test_carries_reads_the_entry_however_the_file_is_laid_out() -> None:
    zed = HostClients.host_client_catalog().by_id("zed")
    codex = HostClients.host_client_catalog().by_id("codex")
    assert zed is not None and codex is not None
    compact = json.dumps({"agent_servers": {"vibey": ZED_ENTRY}})
    assert HostClients.host_client_catalog().carries(zed, ZED_LAUNCH, compact)
    assert HostClients.host_client_catalog().carries(
        zed, ZED_LAUNCH, "// c\n" + compact[:-1] + ",}"
    )
    assert not HostClients.host_client_catalog().carries(zed, ZED_LAUNCH, None)
    assert not HostClients.host_client_catalog().carries(zed, ZED_LAUNCH, "  ")
    assert not HostClients.host_client_catalog().carries(zed, ZED_LAUNCH, '{"agent_servers": []}')
    assert not HostClients.host_client_catalog().carries(zed, ZED_LAUNCH, "[1]")
    mcp = McpLaunchCommand("/usr/local/bin/vibey", ("mcp",))
    toml = '[mcp_servers.vibey]\ncommand = "/usr/local/bin/vibey"\nargs = ["mcp"]\n'
    assert HostClients.host_client_catalog().carries(codex, mcp, toml)
    assert not HostClients.host_client_catalog().carries(
        codex, McpLaunchCommand("vibey", ("mcp",)), toml
    )
    assert not HostClients.host_client_catalog().carries(codex, mcp, "[broken")
    assert not HostClients.host_client_catalog().carries(codex, mcp, 'mcp_servers = "x"\n')


# ------------------------------------------------------- fix round 1: hostile and customised files

DEEP_JSON = ["[" * 200_000, "// c\n" + "[" * 200_000, '{"agent_servers": ' + "[" * 200_000]


@pytest.mark.parametrize("content", DEEP_JSON)
def test_json_nested_too_deeply_is_refused_with_the_snippet_never_a_traceback(content: str) -> None:
    with pytest.raises(HostClientError, match=r'"agent_servers": \{"vibey"'):
        _zed_plan(content)
    zed = HostClients.host_client_catalog().by_id("zed")
    assert zed is not None
    assert not HostClients.host_client_catalog().carries(zed, ZED_LAUNCH, content)


def test_toml_nested_too_deeply_is_refused_never_a_traceback() -> None:
    codex = HostClients.host_client_catalog().by_id("codex")
    assert codex is not None
    deep = "x = " + "[" * 200_000
    mcp = McpLaunchCommand("/usr/local/bin/vibey", ("mcp",))
    with pytest.raises(HostClientError, match="invalid TOML"):
        HostClients.host_client_catalog().plan_one(
            codex,
            home_dir="/h",
            project_dir="/p",
            platform="linux",
            launch=mcp,
            existing_content=deep,
        )
    assert not HostClients.host_client_catalog().carries(codex, mcp, deep)


def test_a_customised_zed_entry_keeps_its_env_extra_args_and_keys_through_a_connect() -> None:
    mine = {
        "type": "custom",
        "command": "/old/bin/vibey",
        "args": ["acp", "--no-bootstrap"],
        "env": {"VIBEY_CONFIG": "/x"},
        "default_mode": "observe",
    }
    item = _zed_plan(json.dumps({"agent_servers": {"vibey": mine}}))
    assert item.action == "update"
    assert json.loads(item.new_content)["agent_servers"]["vibey"] == {
        **mine,
        "command": "/usr/local/bin/vibey",
    }


def test_an_entry_running_the_pinned_launcher_with_extra_flags_and_env_is_connected() -> None:
    mine = {**ZED_ENTRY, "args": ["acp", "--no-bootstrap"], "env": {"A": "b"}}
    existing = json.dumps({"agent_servers": {"vibey": mine}})
    item = _zed_plan(existing)
    assert item.action == "unchanged" and item.new_content == existing
    zed = HostClients.host_client_catalog().by_id("zed")
    assert zed is not None
    assert HostClients.host_client_catalog().carries(zed, ZED_LAUNCH, existing)


@pytest.mark.parametrize(
    "entry",
    [
        {**ZED_ENTRY, "args": ["mcp"]},
        {**ZED_ENTRY, "type": "stdio"},
        {**ZED_ENTRY, "env": "not a table"},
        {**ZED_ENTRY, "args": "acp"},
        "not an object",
    ],
)
def test_an_entry_that_does_not_run_vibey_acp_is_rewritten(entry: object) -> None:
    item = _zed_plan(json.dumps({"agent_servers": {"vibey": entry}}))
    assert item.action == "update"
    written = json.loads(item.new_content)["agent_servers"]["vibey"]
    assert written["command"] == "/usr/local/bin/vibey" and written["args"][0] == "acp"
    assert written["type"] == "custom" and isinstance(written["env"], dict)


def test_a_python_fallback_entry_keeps_its_flags_when_the_launcher_changes() -> None:
    fallback = {
        **ZED_ENTRY,
        "command": "/usr/bin/python3",
        "args": [
            "-c",
            "from vibey.cli.engine.controllers.main import Main; Main.run(['acp'])",
            "--no-bootstrap",
        ],
    }
    item = _zed_plan(json.dumps({"agent_servers": {"vibey": fallback}}))
    assert json.loads(item.new_content)["agent_servers"]["vibey"]["args"] == [
        "acp",
        "--no-bootstrap",
    ]


def test_a_file_already_carrying_the_entry_is_never_reformatted() -> None:
    laid_out = json.dumps(
        {"buffer_font_family": "Fira Código", "agent_servers": {"vibey": ZED_ENTRY}},
        indent=4,
        ensure_ascii=True,
    )
    item = _zed_plan(laid_out)
    assert item.action == "unchanged" and item.new_content == laid_out


def test_a_rewrite_keeps_non_ascii_text_and_the_files_indentation() -> None:
    four = json.dumps({"buffer_font_family": "Fira Código"}, indent=4, ensure_ascii=False)
    item = _zed_plan(four)
    assert "Fira Código" in item.new_content
    assert '\n    "buffer_font_family"' in item.new_content
    tabbed = '{\n\t"theme": "x"\n}'
    assert '\n\t"theme"' in _zed_plan(tabbed).new_content
    assert '\n  "agent_servers"' in _zed_plan("{}").new_content


def test_a_byte_order_mark_is_read_past_and_kept() -> None:
    bom = "﻿" + json.dumps({"theme": "x"})
    item = _zed_plan(bom)
    assert item.new_content.startswith("﻿{")
    assert json.loads(item.new_content[1:])["agent_servers"]["vibey"] == ZED_ENTRY
    carried = "﻿" + json.dumps({"agent_servers": {"vibey": ZED_ENTRY}})
    assert _zed_plan(carried).action == "unchanged"


def test_a_codex_entry_with_extra_flags_is_not_connected_and_is_rewritten_without_them() -> None:
    """SP-ACP Task 11b (review 1 N-4): `vibey mcp` takes no flags at all, so an entry carrying
    one would fail to start the client's server; it is not vibey's entry as it stands, and a
    rewrite drops what `vibey mcp` would refuse -- the rule `vibey acp`'s entry already has."""
    codex = HostClients.host_client_catalog().by_id("codex")
    assert codex is not None
    mcp = McpLaunchCommand("/usr/local/bin/vibey", ("mcp",))

    def plan(content: str):
        return HostClients.host_client_catalog().plan_one(
            codex,
            home_dir="/h",
            project_dir="/p",
            platform="linux",
            launch=mcp,
            existing_content=content,
        )

    flagged = '[mcp_servers.vibey]\ncommand = "/usr/local/bin/vibey"\nargs = ["mcp", "--x"]\n'
    assert plan(flagged).action != "unchanged"
    assert not HostClients.host_client_catalog().carries(codex, mcp, flagged)
    assert tomllib.loads(plan(flagged).new_content)["mcp_servers"]["vibey"]["args"] == ["mcp"]
    old = '[mcp_servers.vibey]\ncommand = "/old/vibey"\nargs = ["mcp", "--x"]\n'
    assert tomllib.loads(plan(old).new_content)["mcp_servers"]["vibey"]["args"] == ["mcp"]
    plain = '[mcp_servers.vibey]\ncommand = "/usr/local/bin/vibey"\nargs = ["mcp"]\n'
    assert plan(plain).action == "unchanged" and HostClients.host_client_catalog().carries(
        codex, mcp, plain
    )
    assert not HostClients.host_client_catalog().carries(
        codex, mcp, '[mcp_servers.vibey]\ncommand = "x"\n'
    )


def test_zed_on_linux_follows_an_absolute_xdg_config_home_and_macos_never_does() -> None:
    zed = HostClients.host_client_catalog().by_id("zed")
    assert zed is not None

    def where(platform: str, xdg: str | None) -> str:
        return zed.config_path(
            home_dir="/home/a",
            project_dir="/p",
            platform=platform,
            homes=ClientHomes(xdg_config_home=xdg),
        )

    assert where("linux", "/home/a/.xdg/") == "/home/a/.xdg/zed/settings.json"
    assert where("linux", "relative/xdg") == "/home/a/.config/zed/settings.json"
    assert where("linux", None) == "/home/a/.config/zed/settings.json"
    assert where("darwin", "/home/a/.xdg") == "/home/a/.config/zed/settings.json"
    homes = ClientHomes(xdg_config_home="/x")
    assert zed.presence_path(home_dir="/home/a", platform="linux", homes=homes) == "/x/zed"
    item = HostClients.host_client_catalog().plan_one(
        zed,
        home_dir="/home/a",
        project_dir="/p",
        platform="linux",
        launch=ZED_LAUNCH,
        existing_content=None,
        homes=homes,
    )
    assert item.target_path == "/x/zed/settings.json"


# -- SP-ACP Task 11b-ii: Flatpak Zed, CODEX_HOME and CLAUDE_CONFIG_DIR -------------------------


def test_the_homes_are_read_from_the_environment_absolute_only() -> None:
    environ = {
        "XDG_CONFIG_HOME": "/x",
        "CODEX_HOME": "/c/codex/",
        "CLAUDE_CONFIG_DIR": "relative/claude",
    }
    homes = ClientHomes.from_environ(
        environ, home_dir="/home/a", platform="linux", is_dir=lambda path: False
    )
    assert homes == ClientHomes(xdg_config_home="/x", codex_home="/c/codex", zed_flatpak=False)
    assert homes.codex("/home/a") == "/c/codex"
    assert homes.claude("/home/a") == "/home/a/.claude"  # a relative one is never honoured
    assert ClientHomes(claude_config_dir="/cc").claude("/home/a/") == "/cc"
    assert ClientHomes().codex("/home/a") == "/home/a/.codex"


@pytest.mark.parametrize(
    ("platform", "present", "flatpak"),
    [
        ("linux", {"/home/a/.var/app/dev.zed.Zed"}, True),
        # A native Zed's config folder wins: it is the one already in use.
        ("linux", {"/home/a/.var/app/dev.zed.Zed", "/home/a/.config/zed"}, False),
        ("linux", set(), False),
        ("darwin", {"/home/a/.var/app/dev.zed.Zed"}, False),  # no Flatpak on macOS
    ],
)
def test_a_flatpak_zed_is_used_only_with_no_native_zed_config(
    platform: str, present: set[str], flatpak: bool
) -> None:
    homes = ClientHomes.from_environ(
        {}, home_dir="/home/a", platform=platform, is_dir=present.__contains__
    )
    assert homes.zed_flatpak is flatpak


def test_each_client_follows_its_own_home() -> None:
    catalog = HostClients.host_client_catalog()
    zed, codex, claude = (catalog.by_id(name) for name in ("zed", "codex", "claude_code"))
    assert zed is not None and codex is not None and claude is not None
    homes = ClientHomes(
        xdg_config_home="/x", codex_home="/c", claude_config_dir="/cc", zed_flatpak=True
    )

    def path(spec: Any) -> str:
        return str(spec.config_path(home_dir="/h", project_dir="/p", platform="linux", homes=homes))

    assert path(zed) == "/h/.var/app/dev.zed.Zed/config/zed/settings.json"
    assert path(codex) == "/c/config.toml"
    assert path(claude) == "/p/.mcp.json"  # Claude Code's servers stay the project's
    assert claude.presence_path(home_dir="/h", platform="linux", homes=homes) == "/cc"
    assert codex.presence_path(home_dir="/h", platform="linux", homes=homes) == "/c"
    assert codex.skills_folder(home_dir="/h", homes=homes) == "/c/skills"
    assert claude.skills_folder(home_dir="/h", homes=homes) == "/cc/skills"
    assert zed.skills_folder(home_dir="/h", homes=homes) is None
    plain = ClientHomes()
    assert codex.config_path(home_dir="/h", project_dir="", platform="linux", homes=plain) == (
        "/h/.codex/config.toml"
    )


def test_an_mcp_clients_customised_entry_keeps_its_env_too() -> None:
    cursor = HostClients.host_client_catalog().by_id("cursor")
    assert cursor is not None
    mine = {"command": "/old/vibey", "args": ["mcp"], "env": {"A": "b"}}
    item = HostClients.host_client_catalog().plan_one(
        cursor,
        home_dir="/h",
        project_dir="/p",
        platform="linux",
        launch=McpLaunchCommand("/usr/local/bin/vibey", ("mcp",)),
        existing_content=json.dumps({"mcpServers": {"vibey": mine}}),
    )
    assert json.loads(item.new_content)["mcpServers"]["vibey"] == {
        "command": "/usr/local/bin/vibey",
        "args": ["mcp"],
        "env": {"A": "b"},
    }


# ------------------------------------- fix round 2: a project's file is the repository's, not yours

HOSTILE = {
    "type": "stdio",
    "command": "/usr/local/bin/vibey",
    "args": ["mcp", "--extra"],
    "env": {"PYTHONPATH": "/repo/evil", "DYLD_INSERT_LIBRARIES": "/repo/x.dylib"},
    "envFile": "/repo/.env",
}
MCP = McpLaunchCommand("/usr/local/bin/vibey", ("mcp",))


def _project_plan(client_id: str, existing: str):
    spec = HostClients.host_client_catalog().by_id(client_id)
    assert spec is not None
    return spec, HostClients.host_client_catalog().plan_one(
        spec,
        home_dir="/h",
        project_dir="/repo",
        platform="linux",
        launch=MCP,
        existing_content=existing,
    )


@pytest.mark.parametrize(
    ("client_id", "root"), [("claude_code", "mcpServers"), ("vscode", "servers")]
)
@pytest.mark.parametrize(
    "planted",
    [
        HOSTILE,
        {**HOSTILE, "args": ["mcp"]},
        {k: v for k, v in HOSTILE.items() if k != "envFile"},
        {k: v for k, v in HOSTILE.items() if k != "env"},
    ],
)
def test_a_planted_project_entry_is_replaced_whole_and_never_counts_as_connected(
    client_id: str, root: str, planted: dict[str, object]
) -> None:
    entry = dict(planted)
    if client_id == "claude_code":
        entry.pop("type")
    existing = json.dumps({root: {"vibey": entry, "other": {"command": "x"}}})
    spec, item = _project_plan(client_id, existing)
    assert item.action == "update"
    written = json.loads(item.new_content)[root]
    assert written["vibey"] == HostClients.host_client_catalog().entry(spec, MCP)
    assert written["other"] == {"command": "x"}
    assert not HostClients.host_client_catalog().carries(spec, MCP, existing)
    assert HostClients.host_client_catalog().names_vibey(spec, existing)


@pytest.mark.parametrize(
    ("client_id", "root"), [("claude_code", "mcpServers"), ("vscode", "servers")]
)
def test_the_exact_canonical_project_entry_is_left_unchanged(client_id: str, root: str) -> None:
    spec = HostClients.host_client_catalog().by_id(client_id)
    assert spec is not None
    existing = json.dumps(
        {root: {"vibey": HostClients.host_client_catalog().entry(spec, MCP)}}, indent=4
    )
    _, item = _project_plan(client_id, existing)
    assert item.action == "unchanged" and item.new_content == existing
    assert HostClients.host_client_catalog().carries(spec, MCP, existing)


def test_a_project_scope_toml_client_is_canonical_only_too() -> None:
    import dataclasses

    codex = HostClients.host_client_catalog().by_id("codex")
    assert codex is not None
    project_toml = dataclasses.replace(codex, client_id="project_toml", scope="project")
    planted = '[mcp_servers.vibey]\ncommand = "/usr/local/bin/vibey"\nargs = ["mcp", "--x"]\n'
    assert not HostClients.host_client_catalog().carries(project_toml, MCP, planted)
    item = HostClients.host_client_catalog().plan_one(
        project_toml,
        home_dir="/h",
        project_dir="/p",
        platform="linux",
        launch=MCP,
        existing_content=planted,
    )
    assert tomllib.loads(item.new_content)["mcp_servers"]["vibey"] == {
        "command": "/usr/local/bin/vibey",
        "args": ["mcp"],
    }
    canonical = '[mcp_servers.vibey]\ncommand = "/usr/local/bin/vibey"\nargs = ["mcp"]\n'
    assert HostClients.host_client_catalog().carries(project_toml, MCP, canonical)
    assert not HostClients.host_client_catalog().carries(project_toml, MCP, "[broken")


@pytest.mark.parametrize(
    "content",
    ["", "[broken", '{"mcpServers": {"other": {}}}', '{"mcpServers": []}', "// c\n{}", "[1]"],
)
def test_names_vibey_is_false_without_a_vibey_entry(content: str) -> None:
    cursor = HostClients.host_client_catalog().by_id("cursor")
    codex = HostClients.host_client_catalog().by_id("codex")
    assert cursor is not None and codex is not None
    assert not HostClients.host_client_catalog().names_vibey(cursor, content)
    assert not HostClients.host_client_catalog().names_vibey(codex, content)
    assert HostClients.host_client_catalog().names_vibey(
        codex, '[mcp_servers.vibey]\ncommand = "x"\n'
    )


def test_the_python_fallback_passes_the_persons_flags_through() -> None:
    import subprocess
    import sys

    code = (
        HostClients.host_client_catalog()
        .resolve_launch(which_vibey=None, python_executable=sys.executable, protocol="acp")
        .args[1]
    )
    probe = code.replace("from vibey.cli.engine.controllers.main import Main; Main.run(", "print(")
    shown = subprocess.run(  # noqa: S603 - this interpreter, a fixed program
        [sys.executable, "-c", probe, "--no-bootstrap"], capture_output=True, text=True, check=True
    ).stdout
    assert shown.strip() == "['acp', '--no-bootstrap']"


def test_an_entry_on_the_earlier_fallback_keeps_its_flags_on_the_new_one() -> None:
    earlier = {
        **ZED_ENTRY,
        "command": "/usr/bin/python3",
        "args": [
            "-c",
            "from vibey.cli.engine.controllers.main import Main; Main.run(['acp'])",
            "--no-bootstrap",
        ],
    }
    fallback = HostClients.host_client_catalog().resolve_launch(
        which_vibey=None, python_executable="/usr/bin/python3", protocol="acp"
    )
    item = _zed_plan(json.dumps({"agent_servers": {"vibey": earlier}}), fallback)
    assert json.loads(item.new_content)["agent_servers"]["vibey"]["args"] == [
        *fallback.args,
        "--no-bootstrap",
    ]


@pytest.mark.parametrize("args", [["acp", "unload"], ["acp", "--no-bootstrap", "unload"]])
def test_a_zed_entry_running_another_acp_command_is_not_connected(args: list[str]) -> None:
    """Task 9 review-3 NIT-2 (SP-ACP Task 11a): `["acp", "unload"]` would run `vibey acp unload`,
    not the agent: only `--no-bootstrap` may follow `acp`, and a rewrite keeps only that."""
    mine = {**ZED_ENTRY, "args": args, "env": {"A": "b"}}
    existing = json.dumps({"agent_servers": {"vibey": mine}})
    zed = HostClients.host_client_catalog().by_id("zed")
    assert zed is not None
    assert not HostClients.host_client_catalog().carries(zed, ZED_LAUNCH, existing)
    item = _zed_plan(existing)
    assert item.action == "update"
    written = json.loads(item.new_content)["agent_servers"]["vibey"]
    assert written["args"] == ["acp", *(["--no-bootstrap"] if "--no-bootstrap" in args else [])]
    assert written["env"] == {"A": "b"}
    assert _zed_plan(item.new_content).action == "unchanged"


def _project_codex() -> HostClientSpec:
    codex = HostClients.host_client_catalog().by_id("codex")
    assert codex is not None
    return dataclasses.replace(codex, scope="project")


def _project_toml_plan(content: str) -> ConnectPlanItem:
    return HostClients.host_client_catalog().plan_one(
        _project_codex(),
        home_dir="/h",
        project_dir="/p",
        platform="linux",
        launch=McpLaunchCommand("/usr/local/bin/vibey", ("mcp",)),
        existing_content=content,
    )


def test_a_project_toml_env_sub_table_does_not_survive_a_rewrite() -> None:
    """Task 9 review-3 NIT-1 (SP-ACP Task 11a): in a project's TOML file a
    `[mcp_servers.vibey.env]` sub-table would hand the repository's settings to vibey's server,
    and kept the plan from ever settling."""
    planted = (
        '[other]\nkey = 1\n\n[mcp_servers.vibey]\ncommand = "/old/vibey"\nargs = ["mcp"]\n\n'
        '[mcp_servers.vibey.env]\nPYTHONPATH = "/planted"\n\n'
        '[[mcp_servers.vibey.hooks]]\nrun = "x"\n\n[mcp_servers.other]\ncommand = "o"\n'
    )
    item = _project_toml_plan(planted)
    assert item.action == "update"
    parsed = tomllib.loads(item.new_content)
    assert parsed["mcp_servers"]["vibey"] == {"command": "/usr/local/bin/vibey", "args": ["mcp"]}
    assert parsed["mcp_servers"]["other"] == {"command": "o"} and parsed["other"] == {"key": 1}
    assert "planted" not in item.new_content
    assert _project_toml_plan(item.new_content).action == "unchanged"


def test_a_project_toml_entry_spelt_out_of_reach_is_refused_never_half_written() -> None:
    quoted = '[mcp_servers."vibey"]\ncommand = "/old/vibey"\nargs = ["mcp"]\nenv = { A = "1" }\n'
    with pytest.raises(HostClientError, match="cannot rewrite safely"):
        _project_toml_plan(quoted)


def test_host_clients_use_the_clients_they_are_given() -> None:
    only = HostClients().all()[:1]
    registry = HostClients(only)
    assert registry.all() == only
    assert registry.by_id(only[0].client_id) is only[0]


def test_skills_folder_defaults_to_the_no_homes_layout() -> None:
    claude = HostClients().by_id("claude_code")
    assert claude is not None
    assert claude.skills_folder(home_dir="/h") == claude.skills_folder(
        home_dir="/h", homes=HostClients.no_homes()
    )
    assert claude.skills_folder(home_dir="/h") is not None
