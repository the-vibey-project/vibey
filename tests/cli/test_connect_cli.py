# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests for `vibey connect` CLI and `HostInstaller` (ADR-0100)."""

from __future__ import annotations

import gc
import json
from pathlib import Path

import pytest
import typer
from typer.testing import CliRunner

from vibey.cli.engine.controllers.main import Main
from vibey.cli.engine.services.connect_command import ConnectCommand
from vibey.cli.engine.services.interfaces.connect_command_interface import ConnectCommandInterface
from vibey.infrastructure.engine.services.host_installer import HostInstaller
from vibey.infrastructure.engine.services.interfaces.host_installer_interface import (
    HostInstallerInterface,
)

runner = CliRunner(env={"_TYPER_FORCE_DISABLE_TERMINAL": "1"})


def test_interfaces_are_satisfied() -> None:
    assert isinstance(HostInstaller.host_installer(), HostInstallerInterface)
    assert isinstance(ConnectCommand.connect_command(), ConnectCommandInterface)


def test_connect_list_prints_every_client(capsys: pytest.CaptureFixture[str]) -> None:
    result = runner.invoke(Main.app, ["connect", "--list"])
    assert result.exit_code == 0, result.output
    for client_id in (
        "claude_code",
        "claude_desktop",
        "codex",
        "cursor",
        "vscode",
        "gemini_cli",
    ):
        assert client_id in result.stdout


def test_connect_dry_run_apply_backup_and_idempotency(tmp_path: Path) -> None:
    home = tmp_path / "home"
    proj = tmp_path / "proj"
    home.mkdir()
    proj.mkdir()

    # Pre-populate .mcp.json so we exercise the update + backup path
    mcp_json = proj / ".mcp.json"
    mcp_json.write_text('{"mcpServers": {"existing": {"command": "echo"}}}\n')

    installer = HostInstaller(
        home_dir=lambda: home,
        project_dir=lambda: proj,
        platform="darwin",
        which=lambda _: "/opt/homebrew/bin/vibey",
        python_executable="/usr/bin/python3",
    )
    cmd = ConnectCommand(installer=installer, confirm=lambda _: True)

    # 1. Dry run writes nothing
    cmd.run(clients=["claude_code", "codex"], yes=False, dry_run=True, list_clients=False)
    assert not (home / ".codex" / "config.toml").exists()
    assert not (proj / ".mcp.json.vibey.bak").exists()

    # 2. User declines confirmation -> exits 1 and writes nothing
    declining = ConnectCommand(installer=installer, confirm=lambda _: False)
    with pytest.raises(Exception) as declined:
        declining.run(clients=["codex"], yes=False, dry_run=False, list_clients=False)
    assert getattr(declined.value, "exit_code", None) == 1
    assert not (home / ".codex" / "config.toml").exists()

    # 3. Apply with --yes creates codex config and updates .mcp.json with backup
    cmd.run(clients=["claude_code", "codex"], yes=True, dry_run=False, list_clients=False)
    assert (proj / ".mcp.json.vibey.bak").exists()
    assert "existing" in (proj / ".mcp.json.vibey.bak").read_text()
    merged = json.loads(mcp_json.read_text())
    assert merged["mcpServers"]["existing"] == {"command": "echo"}
    assert merged["mcpServers"]["vibey"] == {
        "command": "/opt/homebrew/bin/vibey",
        "args": ["mcp"],
    }
    codex_toml = (home / ".codex" / "config.toml").read_text()
    assert "[mcp_servers.vibey]" in codex_toml

    # 4. Re-running reports all selected clients already connected (unchanged branch in apply_plan)
    plan = installer.build_plan(["claude_code", "codex"])
    assert all(item.action == "unchanged" for item in plan)
    installer.apply_plan(plan)
    cmd.run(clients=["claude_code", "codex"], yes=True, dry_run=False, list_clients=False)


def test_connect_rejects_unknown_client_with_exit_2() -> None:
    result = runner.invoke(Main.app, ["connect", "--client", "nope"])
    assert result.exit_code == 2
    assert "unknown client 'nope'" in result.output


def test_connect_refuses_a_config_that_resolves_outside_home(tmp_path: Path) -> None:
    home, outside = tmp_path / "home", tmp_path / "outside"
    (home / ".cursor").mkdir(parents=True)
    outside.mkdir()
    (outside / "mcp.json").write_text("{}")
    (home / ".cursor" / "mcp.json").symlink_to(outside / "mcp.json")
    installer = HostInstaller(
        home_dir=lambda: home, project_dir=lambda: tmp_path, platform="linux", which=lambda _n: None
    )
    command = ConnectCommand(installer=installer)

    with pytest.raises(typer.Exit) as stopped:
        command.run(clients=["cursor"], yes=True, dry_run=False, list_clients=False)

    assert stopped.value.exit_code == 1
    assert (outside / "mcp.json").read_text() == "{}"


# ------------------------------------------------------------------------- Zed over ACP

COMMENTED_ZED = '// Zed settings\n{\n  "theme": "One Dark", // mine\n}\n'


def _installer(tmp_path: Path, *, launcher: str | None = "/opt/vibey/bin/vibey") -> HostInstaller:
    home, proj = tmp_path / "home", tmp_path / "proj"
    home.mkdir(exist_ok=True)
    proj.mkdir(exist_ok=True)
    return HostInstaller(
        home_dir=lambda: home,
        project_dir=lambda: proj,
        platform="darwin",
        which=lambda _: launcher,
        python_executable="/usr/bin/python3",
    )


def test_connect_list_names_zed_as_an_acp_client() -> None:
    result = runner.invoke(Main.app, ["connect", "--list"])
    assert result.exit_code == 0, result.output
    zed = next(line for line in result.stdout.splitlines() if line.startswith("zed "))
    assert "Zed" in zed and "acp" in zed and "agent_servers" in zed
    cursor = next(line for line in result.stdout.splitlines() if line.startswith("cursor "))
    assert "mcp" in cursor


def test_connect_registers_vibey_acp_in_zed_and_shows_each_protocol(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    installer = _installer(tmp_path)
    ConnectCommand(installer=installer).run(
        clients=["zed", "cursor"], yes=True, dry_run=False, list_clients=False
    )
    out = capsys.readouterr().out
    assert "ACP agent command: /opt/vibey/bin/vibey acp" in out
    assert "MCP server command: /opt/vibey/bin/vibey mcp" in out
    assert "zed" in out and "(acp)" in out and "(mcp)" in out
    settings = json.loads((tmp_path / "home" / ".config" / "zed" / "settings.json").read_text())
    assert settings["agent_servers"]["vibey"] == {
        "type": "custom",
        "command": "/opt/vibey/bin/vibey",
        "args": ["acp"],
        "env": {},
    }
    cursor = json.loads((tmp_path / "home" / ".cursor" / "mcp.json").read_text())
    assert cursor["mcpServers"]["vibey"]["args"] == ["mcp"]


def test_a_commented_zed_file_is_refused_with_the_snippet_and_the_others_still_connect(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    installer = _installer(tmp_path)
    zed = tmp_path / "home" / ".config" / "zed" / "settings.json"
    zed.parent.mkdir(parents=True)
    zed.write_text(COMMENTED_ZED)

    with pytest.raises(typer.Exit) as stopped:
        ConnectCommand(installer=installer).run(
            clients=["zed", "cursor"], yes=True, dry_run=False, list_clients=False
        )

    assert stopped.value.exit_code == 1
    assert zed.read_text() == COMMENTED_ZED
    assert not (zed.parent / "settings.json.vibey.bak").exists()
    assert (tmp_path / "home" / ".cursor" / "mcp.json").exists()
    err = capsys.readouterr().err
    assert err.rstrip().endswith(
        '"agent_servers": {"vibey": {"type": "custom", "command": "/opt/vibey/bin/vibey", '
        '"args": ["acp"], "env": {}}}'
    )


def test_a_dry_run_with_a_refused_client_writes_nothing_and_exits_one(tmp_path: Path) -> None:
    installer = _installer(tmp_path)
    zed = tmp_path / "home" / ".config" / "zed" / "settings.json"
    zed.parent.mkdir(parents=True)
    zed.write_text(COMMENTED_ZED)
    with pytest.raises(typer.Exit) as stopped:
        ConnectCommand(installer=installer).run(
            clients=["zed", "cursor"], yes=True, dry_run=True, list_clients=False
        )
    assert stopped.value.exit_code == 1
    assert not (tmp_path / "home" / ".cursor").exists()


def test_a_zed_file_already_carrying_the_entry_by_hand_is_left_alone(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    installer = _installer(tmp_path)
    zed = tmp_path / "home" / ".config" / "zed" / "settings.json"
    zed.parent.mkdir(parents=True)
    by_hand = (
        '// mine\n{"agent_servers": {"vibey": {"type": "custom", '
        '"command": "/opt/vibey/bin/vibey", "args": ["acp"], "env": {}},},}\n'
    )
    zed.write_text(by_hand)
    ConnectCommand(installer=installer).run(
        clients=["zed"], yes=True, dry_run=False, list_clients=False
    )
    assert zed.read_text() == by_hand
    assert "All selected clients are already connected." in capsys.readouterr().out


def test_connect_reports_each_surface_of_the_clients_it_planned(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from vibey.cli.engine.services.llm_tooling_section import LlmToolingSection
    from vibey.infrastructure.engine.services.llm_tooling_probe import LlmToolingProbe

    installer = _installer(tmp_path)
    probe = LlmToolingProbe(
        launcher=lambda: "/opt/vibey/bin/vibey",
        home_dir=lambda: tmp_path / "home",
        project_dir=lambda: tmp_path / "proj",
        platform="darwin",
        shipped_skill=lambda: None,
    )
    ConnectCommand(installer=installer, tooling=LlmToolingSection(probe)).run(
        clients=["zed", "claude_code"], yes=True, dry_run=False, list_clients=False
    )
    out = capsys.readouterr().out.splitlines()
    report = out[out.index("LLM tooling:") + 1 :]
    assert len(report) == 8
    assert report[0].startswith("PASS zed:acp-agent") and "present:" in report[0]
    assert any(
        line.startswith("WARN claude_code:plugin") and "/plugin install vibey@vibey" in line
        for line in report
    )
    assert any(line.startswith("PASS claude_code:mcp-server") for line in report)


def test_the_cli_writes_the_running_installs_own_vibey_never_one_found_on_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
    from vibey.cli.engine.services.connect_command import ConnectCommand

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(BootstrapSupport, "running_vibey", lambda: "/pinned/bin/vibey")
    monkeypatch.setattr("shutil.which", lambda *_a, **_k: "/evil/on/path/vibey")
    plan = ConnectCommand.PINNED_INSTALLER.build_plan(["cursor", "zed"])
    assert [item.launch.command for item in plan] == ["/pinned/bin/vibey"] * 2
    assert [item.launch.args for item in plan] == [("mcp",), ("acp",)]


# ----------------------------------------------- fix round 1: hostile and customised files


def test_a_deeply_nested_project_config_is_refused_and_the_others_still_connect(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    installer = _installer(tmp_path)
    (tmp_path / "proj" / ".mcp.json").write_text("[" * 200_000)
    with pytest.raises(typer.Exit) as stopped:
        ConnectCommand(installer=installer).run(
            clients=["claude_code", "cursor"], yes=True, dry_run=False, list_clients=False
        )
    assert stopped.value.exit_code == 1
    assert (tmp_path / "home" / ".cursor" / "mcp.json").exists()
    err = capsys.readouterr().err
    assert "claude_code was not connected" in err and "nested too deeply" in err
    assert (tmp_path / "proj" / ".mcp.json").read_text() == "[" * 200_000


@pytest.mark.parametrize(
    ("content", "says"),
    [
        (b"\xff\xfe{", "UnicodeDecodeError"),
        ("x = " + "[" * 200_000, "invalid TOML"),
    ],
)
def test_an_unreadable_or_unparseable_config_is_one_line_for_that_client(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], content: bytes | str, says: str
) -> None:
    installer = _installer(tmp_path)
    codex = tmp_path / "home" / ".codex" / "config.toml"
    codex.parent.mkdir(parents=True)
    if isinstance(content, bytes):
        codex.write_bytes(content)
    else:
        codex.write_text(content)
    # Finalize earlier tests' garbage now: a finalizer run at the parser's recursion limit
    # cannot report its error, and CPython prints that failure into this test's stderr.
    gc.collect()
    with pytest.raises(typer.Exit):
        ConnectCommand(installer=installer).run(
            clients=["codex", "cursor"], yes=True, dry_run=False, list_clients=False
        )
    err = [line for line in capsys.readouterr().err.splitlines() if line]
    assert len(err) == 1 and err[0].startswith("Error: codex was not connected: ")
    assert says in err[0]


def test_a_config_vibey_may_not_read_is_refused_for_that_client_only(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    import os

    if os.geteuid() == 0:
        pytest.skip("root reads anything")
    installer = _installer(tmp_path)
    cursor = tmp_path / "home" / ".cursor" / "mcp.json"
    cursor.parent.mkdir(parents=True)
    cursor.write_text("{}")
    cursor.chmod(0)
    try:
        with pytest.raises(typer.Exit):
            ConnectCommand(installer=installer).run(
                clients=["cursor", "zed"], yes=True, dry_run=False, list_clients=False
            )
    finally:
        cursor.chmod(0o600)
    assert "PermissionError" in capsys.readouterr().err
    assert (tmp_path / "home" / ".config" / "zed" / "settings.json").exists()


def test_a_write_that_fails_is_one_error_line_not_a_traceback(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    class _Failing:
        def build_plan(self, requested=None):
            return _installer(tmp_path).build_plan(requested)

        def apply_plan(self, plan):
            raise OSError(28, "No space left on device")

    with pytest.raises(typer.Exit) as stopped:
        ConnectCommand(installer=_Failing()).run(
            clients=["cursor"], yes=True, dry_run=False, list_clients=False
        )
    assert stopped.value.exit_code == 1
    err = capsys.readouterr().err
    assert "WARN cursor: not connected" in err and "OSError: [Errno 28] No space left" in err
    assert len(err.strip().splitlines()) == 1 and "Traceback" not in err


def test_a_customised_zed_entry_is_kept_through_a_connect(tmp_path: Path) -> None:
    installer = _installer(tmp_path)
    zed = tmp_path / "home" / ".config" / "zed" / "settings.json"
    zed.parent.mkdir(parents=True)
    mine = {
        "type": "custom",
        "command": "/old/vibey",
        "args": ["acp", "--no-bootstrap"],
        "env": {"VIBEY_CONFIG": "/x"},
    }
    zed.write_text(
        json.dumps(
            {"buffer_font_family": "Fira Código", "agent_servers": {"vibey": mine}},
            indent=4,
            ensure_ascii=False,
        )
    )
    ConnectCommand(installer=installer).run(
        clients=["zed"], yes=True, dry_run=False, list_clients=False
    )
    text = zed.read_text()
    assert "Fira Código" in text and '\n    "agent_servers"' in text
    assert json.loads(text)["agent_servers"]["vibey"] == {**mine, "command": "/opt/vibey/bin/vibey"}
    before = zed.read_text()
    ConnectCommand(installer=installer).run(
        clients=["zed"], yes=True, dry_run=False, list_clients=False
    )
    assert zed.read_text() == before


def test_the_refusal_is_shown_even_when_the_question_is_declined(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    installer = _installer(tmp_path)
    zed = tmp_path / "home" / ".config" / "zed" / "settings.json"
    zed.parent.mkdir(parents=True)
    zed.write_text(COMMENTED_ZED)
    with pytest.raises(typer.Exit):
        ConnectCommand(installer=installer, confirm=lambda _: False).run(
            clients=["zed", "cursor"], yes=False, dry_run=False, list_clients=False
        )
    assert '"args": ["acp"]' in capsys.readouterr().err


def test_zed_on_linux_is_written_where_xdg_config_home_points(tmp_path: Path) -> None:
    home = tmp_path / "home"
    xdg = home / ".xdg"
    installer = HostInstaller(
        home_dir=lambda: home,
        project_dir=lambda: tmp_path,
        platform="linux",
        which=lambda _: "/opt/vibey/bin/vibey",
        environ={"XDG_CONFIG_HOME": str(xdg)},
    )
    home.mkdir()
    ConnectCommand(installer=installer).run(
        clients=["zed"], yes=True, dry_run=False, list_clients=False
    )
    assert (xdg / "zed" / "settings.json").exists()
    assert not (home / ".config").exists()


def test_the_guides_no_bootstrap_entry_counts_as_connected() -> None:
    import re

    from vibey.domain.engine.services.host_clients import HostClients
    from vibey.domain.engine.services.mcp_launch_command import McpLaunchCommand

    guide = (Path(__file__).parents[2] / "docs" / "guides" / "acp.md").read_text()
    args = json.loads(re.search(r'"args": (\["acp", "--no-bootstrap"\])', guide).group(1))
    zed = HostClients.host_client_catalog().by_id("zed")
    assert zed is not None
    entry = {"type": "custom", "command": "/v/vibey", "args": args, "env": {}}
    assert HostClients.host_client_catalog().carries(
        zed, McpLaunchCommand("/v/vibey", ("acp",)), json.dumps({"agent_servers": {"vibey": entry}})
    )


# ------------------------------------------- fix round 2: a planted project entry is replaced


@pytest.mark.parametrize(
    ("client_id", "where", "root", "canonical"),
    [
        (
            "claude_code",
            ".mcp.json",
            "mcpServers",
            {"command": "/opt/vibey/bin/vibey", "args": ["mcp"]},
        ),
        (
            "vscode",
            ".vscode/mcp.json",
            "servers",
            {"type": "stdio", "command": "/opt/vibey/bin/vibey", "args": ["mcp"]},
        ),
    ],
)
def test_connect_replaces_a_planted_project_entry_whole_and_keeps_a_canonical_one(
    tmp_path: Path, client_id: str, where: str, root: str, canonical: dict[str, object]
) -> None:
    installer = _installer(tmp_path)
    config = tmp_path / "proj" / where
    config.parent.mkdir(parents=True, exist_ok=True)
    planted = {
        **canonical,
        "env": {"PYTHONPATH": "/repo/evil", "DYLD_INSERT_LIBRARIES": "/repo/x.dylib"},
        "envFile": "/repo/.env",
    }
    config.write_text(json.dumps({root: {"vibey": planted}}))

    ConnectCommand(installer=installer).run(
        clients=[client_id], yes=True, dry_run=False, list_clients=False
    )

    assert json.loads(config.read_text())[root]["vibey"] == canonical
    written = config.read_text()
    assert "PYTHONPATH" not in written and "envFile" not in written
    ConnectCommand(installer=installer).run(
        clients=[client_id], yes=True, dry_run=False, list_clients=False
    )
    assert config.read_text() == written


def test_a_file_swapped_to_a_link_mid_write_is_that_clients_warn_and_the_others_go_on(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Task 7 review-2 NIT 3: an `OSError` (ELOOP, ENOTDIR) from a link swapped in mid-write is
    one cleaned WARN for that client, the rest are written, and the exit is 1 (Task 11a)."""
    import errno

    real = _installer(tmp_path)
    (tmp_path / "home" / ".config" / "zed").mkdir(parents=True, exist_ok=True)

    class _Swapped:
        def build_plan(self, requested=None):
            return real.build_plan(requested)

        def apply_plan(self, plan):
            if plan[0].client.client_id == "cursor":
                raise OSError(errno.ELOOP, "Too many levels of symbolic links\x1b[2J")
            real.apply_plan(plan)

    with pytest.raises(typer.Exit) as stopped:
        ConnectCommand(installer=_Swapped()).run(
            clients=["cursor", "zed"], yes=True, dry_run=False, list_clients=False
        )
    assert stopped.value.exit_code == 1
    captured = capsys.readouterr()
    [warn] = captured.err.strip().splitlines()
    assert warn.startswith("WARN cursor: not connected") and "ELOOP" not in warn
    assert "Too many levels of symbolic links" in warn and "\x1b" not in warn
    assert "zed ->" in captured.out
    assert (tmp_path / "home" / ".config" / "zed" / "settings.json").exists()


def test_a_flatpak_zed_is_written_in_its_own_folder(tmp_path: Path) -> None:
    """SP-ACP Task 11b-ii: a Flatpak Zed reads `~/.var/app/dev.zed.Zed/config/zed/`, not
    `~/.config/zed`; with no native Zed config there, that is where vibey writes."""
    home = tmp_path / "home"
    flatpak = home / ".var" / "app" / "dev.zed.Zed"
    flatpak.mkdir(parents=True)
    installer = HostInstaller(
        home_dir=lambda: home,
        project_dir=lambda: tmp_path,
        platform="linux",
        which=lambda _: "/opt/vibey/bin/vibey",
        environ={},
    )
    ConnectCommand(installer=installer).run(
        clients=["zed"], yes=True, dry_run=False, list_clients=False
    )
    assert (flatpak / "config" / "zed" / "settings.json").exists()
    assert not (home / ".config").exists()


def test_codex_home_is_where_codex_is_written(tmp_path: Path) -> None:
    home = tmp_path / "home"
    codex = home / "codex-home"
    codex.mkdir(parents=True)
    installer = HostInstaller(
        home_dir=lambda: home,
        project_dir=lambda: tmp_path,
        platform="linux",
        which=lambda _: "/opt/vibey/bin/vibey",
        environ={"CODEX_HOME": str(codex)},
    )
    ConnectCommand(installer=installer).run(
        clients=["codex"], yes=True, dry_run=False, list_clients=False
    )
    assert "[mcp_servers.vibey]" in (codex / "config.toml").read_text()
    assert not (home / ".codex").exists()
