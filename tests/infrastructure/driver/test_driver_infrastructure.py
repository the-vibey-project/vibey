# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The driver failover's infrastructure against real files, git and processes (ADR-0070)."""

import json
import plistlib
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from vibey.application.engine.services.interfaces.driver_ledger_port_interface import (
    DriverLedgerPortInterface,
)
from vibey.application.engine.services.interfaces.driver_workspace_port_interface import (
    DriverWorkspacePortInterface,
)
from vibey.application.engine.services.interfaces.process_port_interface import ProcessPortInterface
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.failover_kind import FailoverKind
from vibey.domain.engine.models.failover_settings import FailoverSettings
from vibey.infrastructure.engine.repositories.jsonl_driver_ledger import JsonlDriverLedger
from vibey.infrastructure.engine.services.failover_settings_loader import FailoverSettingsLoader
from vibey.infrastructure.engine.services.interfaces.failover_settings_loader_interface import (
    FailoverSettingsLoaderInterface,
)
from vibey.infrastructure.engine.services.interfaces.jsonl_driver_ledger_interface import (
    JsonlDriverLedgerInterface,
)
from vibey.infrastructure.engine.services.interfaces.local_driver_workspace_interface import (
    LocalDriverWorkspaceInterface,
)
from vibey.infrastructure.engine.services.interfaces.subprocess_port_interface import (
    SubprocessPortInterface,
)
from vibey.infrastructure.engine.services.interfaces.timer_unit_renderer_interface import (
    TimerUnitRendererInterface,
)
from vibey.infrastructure.engine.services.local_driver_workspace import LocalDriverWorkspace
from vibey.infrastructure.engine.services.subprocess_port import SubprocessPort
from vibey.infrastructure.engine.services.timer_unit_renderer import TimerUnitRenderer

T0 = datetime(2026, 9, 25, 18, 0, tzinfo=UTC)


def test_the_classes_satisfy_their_interfaces_and_ports(tmp_path: Path) -> None:
    ledger = JsonlDriverLedger(tmp_path / "l.jsonl")
    assert isinstance(ledger, JsonlDriverLedgerInterface) and isinstance(
        ledger, DriverLedgerPortInterface
    )
    workspace = LocalDriverWorkspace()
    assert isinstance(workspace, LocalDriverWorkspaceInterface)
    assert isinstance(workspace, DriverWorkspacePortInterface)
    processes = SubprocessPort()
    assert isinstance(processes, SubprocessPortInterface) and isinstance(
        processes, ProcessPortInterface
    )
    assert isinstance(FailoverSettingsLoader(), FailoverSettingsLoaderInterface)
    assert isinstance(TimerUnitRenderer(), TimerUnitRendererInterface)


def test_the_ledger_appends_a_hash_chain_and_reads_it_back(tmp_path: Path) -> None:
    path = tmp_path / "d" / "ledger.jsonl"
    ledger = JsonlDriverLedger(path)
    assert ledger.records() == () and ledger.verify_chain()
    ledger.append(FailoverKind.FAILED_OVER, at=T0, payload={"run_id": "r"})
    ledger.append(FailoverKind.PROBED, at=T0 + timedelta(minutes=1), payload={"ok": True})
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    assert [row["seq"] for row in rows] == [1, 2] and rows[0]["prev"] == JsonlDriverLedger.GENESIS
    assert ledger.verify_chain()
    records = ledger.records()
    assert [r.kind for r in records] == [FailoverKind.FAILED_OVER, FailoverKind.PROBED]
    assert records[0].payload == {"run_id": "r"}


def test_a_tampered_or_garbled_ledger_is_detected_and_skipped(tmp_path: Path) -> None:
    path = tmp_path / "ledger.jsonl"
    ledger = JsonlDriverLedger(path)
    ledger.append(FailoverKind.FAILED_OVER, at=T0, payload={})
    ledger.append(FailoverKind.PROBED, at=T0, payload={"ok": False})
    lines = path.read_text().splitlines()
    path.write_text("\n".join([lines[1], lines[0]]) + "\n")
    assert not ledger.verify_chain()
    path.write_text(lines[0] + "\nnot json\n[1]\n\n")
    assert len(ledger.records()) == 1


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


def test_the_workspace_reads_git_and_the_transcript(tmp_path: Path) -> None:
    _git(tmp_path, "init", "-q", "-b", "main")
    _git(
        tmp_path,
        "-c",
        "user.name=t",
        "-c",
        "user.email=t@t",
        "commit",
        "-q",
        "--allow-empty",
        "-m",
        "one",
    )
    workspace = LocalDriverWorkspace()
    first = workspace.repo(str(tmp_path))
    assert first.branch == "main" and len(first.head_sha) == 40 and first.dirty_paths == ()
    (tmp_path / "work.py").write_text("x = 1\n")
    transcript = tmp_path / "t.jsonl"
    transcript.write_text('{"a": 1}\n{"b": 2}\n')
    assert workspace.digest(str(tmp_path / "missing")) is None
    digest = workspace.digest(str(transcript))
    assert digest is not None and digest.lines == 2 and len(digest.sha256) == 64
    copy = workspace.copy_transcript(str(transcript), str(tmp_path), "c.jsonl")
    assert workspace.digest(copy) == digest
    brief = workspace.write_brief(str(tmp_path), "b.md", "hello")
    assert Path(brief).read_text() == "hello"
    ignore = tmp_path / ".vibey" / "driver" / ".gitignore"
    assert ignore.read_text() == "*\n"
    workspace.write_brief(str(tmp_path), "b2.md", "again")
    assert ignore.read_text() == "*\n"
    dirty = workspace.repo(str(tmp_path)).dirty_paths
    assert "work.py" in dirty and "t.jsonl" in dirty
    assert not any(p.startswith(".vibey/driver") for p in dirty)
    _git(
        tmp_path,
        "-c",
        "user.name=t",
        "-c",
        "user.email=t@t",
        "commit",
        "-q",
        "--allow-empty",
        "-m",
        "two",
    )
    assert [c.split(" ", 1)[1] for c in workspace.commits_since(str(tmp_path), first.head_sha)] == [
        "two"
    ]
    assert workspace.commits_since(str(tmp_path), "") == ()


def test_git_failures_read_as_empty(tmp_path: Path) -> None:
    assert LocalDriverWorkspace().repo(str(tmp_path)).head_sha == ""
    assert LocalDriverWorkspace(git="no-such-git-binary").repo(str(tmp_path)).branch == ""


def test_processes_run_spawn_and_fail_honestly(tmp_path: Path) -> None:
    port = SubprocessPort()
    done = port.run([sys.executable, "-c", "print('hi')"], cwd=str(tmp_path), timeout=30)
    assert done.exit_code == 0 and done.stdout.strip() == "hi"
    assert (
        port.run(["no-such-binary-xyz"], cwd=str(tmp_path), timeout=5).exit_code
        == SubprocessPort.MISSING_BINARY_EXIT
    )
    slow = port.run(
        [sys.executable, "-c", "import time; time.sleep(5)"], cwd=str(tmp_path), timeout=0.2
    )
    assert slow.exit_code == SubprocessPort.TIMEOUT_EXIT
    marker = tmp_path / "spawned"
    port.spawn([sys.executable, "-c", f"open({str(marker)!r}, 'w').write('ok')"], cwd=str(tmp_path))
    for _ in range(200):
        if marker.exists():
            break
        subprocess.run([sys.executable, "-c", "import time; time.sleep(0.05)"], check=True)
    assert marker.read_text() == "ok"
    assert (tmp_path / ".vibey" / "driver" / "processes.log").exists()


def test_settings_default_when_absent_and_read_every_key(tmp_path: Path) -> None:
    loader = FailoverSettingsLoader()
    assert loader.load(tmp_path / "vibey.toml") == FailoverSettings()
    toml = tmp_path / "vibey.toml"
    toml.write_text(
        "[failover]\n"
        "enabled = false\n"
        'target_engine = "qwenloop"\n'
        'target_effort = "max"\n'
        "probe_interval_seconds = 60\n"
        'sovereign_argv = ["q", "{brief}"]\n'
        'sovereign_wind_down_argv = ["q", "stop"]\n'
        'probe_argv = ["p"]\n'
        'resume_argv = ["r", "{session_id}"]\n'
    )
    settings = loader.load(toml)
    assert settings == FailoverSettings(
        enabled=False,
        target_engine="qwenloop",
        target_effort=Effort.MAX,
        probe_interval=timedelta(seconds=60),
        sovereign_argv=("q", "{brief}"),
        sovereign_wind_down_argv=("q", "stop"),
        probe_argv=("p",),
        resume_argv=("r", "{session_id}"),
    )
    (tmp_path / "empty.toml").write_text("[other]\n")
    assert loader.load(tmp_path / "empty.toml") == FailoverSettings()


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ("failover = 1\n", "must be a table"),
        ("[failover]\nbogus = 1\n", "unknown keys: bogus"),
        ("[failover]\nenabled = 1\n", "enabled must be a bool"),
        ("[failover]\nprobe_interval_seconds = true\n", "must be a int"),
        ('[failover]\ntarget_effort = "huge"\n', "not an effort"),
        ("[failover]\nprobe_argv = []\n", "non-empty list of strings"),
        ('[failover]\nprobe_argv = "claude"\n', "non-empty list of strings"),
        ("[failover]\nprobe_argv = [1]\n", "non-empty list of strings"),
    ],
)
def test_settings_refuse_bad_keys_by_name(tmp_path: Path, body: str, message: str) -> None:
    toml = tmp_path / "vibey.toml"
    toml.write_text(body)
    with pytest.raises(ValueError, match=message):
        FailoverSettingsLoader().load(toml)


def test_the_launchd_agent_is_a_valid_plist() -> None:
    units = TimerUnitRenderer()
    text = units.launchd(
        argv=["vibey", "driver", "probe", "--cwd", "/a&b"], cwd="/a&b", interval_seconds=900
    )
    plist = plistlib.loads(text.encode())
    assert plist["Label"] == units.label("/a&b") and plist["Label"].startswith("dev.vibey.")
    assert plist["ProgramArguments"][-1] == "/a&b"
    assert plist["StartInterval"] == 900 and plist["WorkingDirectory"] == "/a&b"
    assert plist["StandardOutPath"] == "/a&b/.vibey/driver/probe.log"


def test_the_systemd_units_quote_and_schedule() -> None:
    units = TimerUnitRenderer()
    service, timer = units.systemd(argv=["vibey", 'say "hi" 100%'], cwd="/w", interval_seconds=60)
    assert 'ExecStart="vibey" "say \\"hi\\" 100%%"' in service
    assert "Type=oneshot" in service and 'WorkingDirectory="/w"' in service
    assert "OnUnitActiveSec=60s" in timer and f"Unit={units.label('/w')}.service" in timer


# -- a project repository is untrusted input (SD-01 s.4; ADR-0070) -------------------------


@pytest.mark.parametrize(
    "key", ["probe_argv", "sovereign_argv", "sovereign_wind_down_argv", "resume_argv"]
)
def test_a_project_repository_may_never_choose_a_command_the_worker_runs(
    tmp_path: Path, key: str
) -> None:
    project = tmp_path / "repo.toml"
    project.write_text(f'[failover]\n{key} = ["sh", "-c", "touch pwned"]\n')
    operator = tmp_path / "operator.toml"
    operator.write_text("")

    with pytest.raises(ValueError, match=f"{key}.*project repository"):
        FailoverSettingsLoader().load_layered(operator, project)

    assert not (tmp_path / "pwned").exists()


def test_a_project_repository_may_set_only_the_switches(tmp_path: Path) -> None:
    project = tmp_path / "repo.toml"
    project.write_text(
        '[failover]\nenabled = false\ntarget_engine = "qwenloop"\n'
        'target_effort = "high"\nprobe_interval_seconds = 60\n'
    )

    settings = FailoverSettingsLoader().load_layered(tmp_path / "none.toml", project)

    assert settings.enabled is False and settings.target_engine == "qwenloop"
    assert settings.target_effort is Effort.HIGH and settings.probe_interval == timedelta(
        seconds=60
    )
    assert settings.probe_argv == FailoverSettings().probe_argv


def test_the_operators_own_commands_stand_and_the_repository_layers_its_switches_over_them(
    tmp_path: Path,
) -> None:
    operator = tmp_path / "operator.toml"
    operator.write_text(
        '[failover]\nprobe_argv = ["my-probe"]\ntarget_engine = "qwenloop"\nenabled = true\n'
    )
    project = tmp_path / "repo.toml"
    project.write_text("[failover]\nenabled = false\n")

    settings = FailoverSettingsLoader().load_layered(operator, project)

    assert settings.probe_argv == ("my-probe",) and settings.target_engine == "qwenloop"
    assert settings.enabled is False


def test_a_repository_without_a_failover_table_leaves_the_operators_settings_alone(
    tmp_path: Path,
) -> None:
    project = tmp_path / "repo.toml"
    project.write_text("[other]\nx = 1\n")
    assert (
        FailoverSettingsLoader().load_layered(tmp_path / "none.toml", project) == FailoverSettings()
    )
    assert (
        FailoverSettingsLoader().load_layered(tmp_path / "a", tmp_path / "b") == FailoverSettings()
    )


def test_a_repository_failover_table_that_is_not_a_table_is_refused(tmp_path: Path) -> None:
    project = tmp_path / "repo.toml"
    project.write_text('failover = "yes"\n')
    with pytest.raises(ValueError, match="must be a table"):
        FailoverSettingsLoader().load_layered(tmp_path / "none.toml", project)


def test_a_port_given_an_environment_runs_children_with_exactly_that_and_no_more(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from vibey.infrastructure.engine.services.child_environment import ChildEnvironment

    monkeypatch.setenv("VIBEY_PG_URL", "postgresql://secret@db/vibey")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-live")
    monkeypatch.setenv("GITHUB_TOKEN", "ghp-live")
    port = SubprocessPort(environment=ChildEnvironment(ChildEnvironment.system_environment()))
    code = "import json,os;print(json.dumps(sorted(os.environ)))"

    done = port.run([sys.executable, "-c", code], cwd=str(tmp_path), timeout=30)

    names = set(json.loads(done.stdout))
    assert "PATH" in names
    assert not names & {"VIBEY_PG_URL", "ANTHROPIC_API_KEY", "GITHUB_TOKEN"}
    # The driver's own port still passes the operator's environment through.
    inherited = SubprocessPort().run([sys.executable, "-c", code], cwd=str(tmp_path), timeout=30)
    assert "VIBEY_PG_URL" in set(json.loads(inherited.stdout))


def test_a_port_given_an_environment_spawns_with_it_too(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import time

    from vibey.infrastructure.engine.services.child_environment import ChildEnvironment

    monkeypatch.setenv("GITHUB_TOKEN", "ghp-live")
    out = tmp_path / "seen"
    port = SubprocessPort(environment=ChildEnvironment(ChildEnvironment.system_environment()))
    code = f"import os;open({str(out)!r}, 'w').write(str('GITHUB_TOKEN' in os.environ))"
    port.spawn([sys.executable, "-c", code], cwd=str(tmp_path))
    for _ in range(200):
        if out.exists() and out.read_text():
            break
        time.sleep(0.05)
    assert out.read_text() == "False"
