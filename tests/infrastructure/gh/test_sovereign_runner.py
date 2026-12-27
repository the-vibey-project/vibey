# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The sovereign review runner, declared in the tree and installed from it (12.c).

Three halves, each held here: the `[runners]` table that declares the runner, the
installer that renders its LaunchAgent and supervisor from that table, and the
supervisor's own refusal to start on any credential but the dedicated, file-based one.
The supervisor is bash, so its refusals are driven through a harness of fake binaries
on `PATH`, the same way `test_templates.py` drives the workflow steps.
"""

from __future__ import annotations

import argparse
import configparser
import dataclasses
import json
import os
import plistlib
import re
import shlex
import shutil
import signal
import subprocess
import time
from pathlib import Path

import pytest

from tests.fakes.gh_cli import StandIn
from vibey.cli.gh.contracts.cli_services import CliServices
from vibey.cli.gh.services.cli import Cli
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.models.launch_agent_unit import (
    LaunchAgentUnit,
)
from vibey.infrastructure.gh.models.pr_automation_config import PrAutomationConfig
from vibey.infrastructure.gh.models.pr_automation_fallback_config import PrAutomationFallbackConfig
from vibey.infrastructure.gh.models.registered_runner import (
    RegisteredRunner,
)
from vibey.infrastructure.gh.models.runner_file import RunnerFile
from vibey.infrastructure.gh.models.runner_plan import RunnerPlan
from vibey.infrastructure.gh.services.finding import Finding
from vibey.infrastructure.gh.services.heartbeat_timer import HeartbeatTimer
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.interfaces.runners_config_interface import (
    RunnersConfigInterface,
)
from vibey.infrastructure.gh.services.interfaces.sovereign_runner_interface import (
    SovereignRunnerInterface,
)
from vibey.infrastructure.gh.services.platform_config import PlatformConfig
from vibey.infrastructure.gh.services.runners_config import RunnersConfig
from vibey.infrastructure.gh.services.sovereign_runner import SovereignRunner

REPO_ROOT = Path(__file__).resolve().parents[3]
SUPERVISOR = SovereignRunner.TEMPLATES / "vibey-runner.sh"
SECRET = "github_pat_NEVERPRINTME0123456789"
UID = 501


def _cfg(tmp_path: Path, **runners: object) -> GhConfig:
    return GhConfig(
        root=tmp_path,
        platform=PlatformConfig(kind="github"),
        runners=RunnersConfig(**{"repository": "o/r", **runners}),  # type: ignore[arg-type]
        pr_automation=PrAutomationConfig(
            fallback=PrAutomationFallbackConfig(runner_label="vibey-local-r")
        ),
    )


class _Launchctl:
    """Records every launchctl argv and answers from a table keyed on the subcommand."""

    def __init__(self, answers: dict[str, tuple[int, str]] | None = None) -> None:
        self.calls: list[tuple[str, ...]] = []
        self.answers = answers or {}

    def __call__(self, argv: tuple[str, ...]) -> tuple[int, str]:
        self.calls.append(argv)
        return self.answers.get(
            argv[1], (113, "Could not find service") if argv[1] == "print" else (0, "")
        )


class _GhStatus:
    """Records each `gh auth status` argv and environment, and answers with one code."""

    def __init__(self, code: int = 0) -> None:
        self.code = code
        self.calls: list[tuple[tuple[str, ...], dict[str, str]]] = []

    def __call__(self, argv: tuple[str, ...], env: dict[str, str]) -> int:
        self.calls.append((argv, env))
        return self.code


def _runner(
    tmp_path: Path, cfg: GhConfig | None = None, launchctl=None, gh=None, platform="darwin"
) -> SovereignRunner:
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    return SovereignRunner(
        cfg or _cfg(tmp_path),
        home=home,
        uid=UID,
        launchctl=launchctl or _Launchctl(),
        gh=gh or _GhStatus(),
        platform=platform,
    )


def _plan(runner: SovereignRunner) -> RunnerPlan:
    plan, problem = runner.render()
    assert problem == "" and plan is not None
    return plan


def _login(home: Path, *, token: bool = True, mode: int = 0o600) -> Path:
    directory = home / ".config" / "gh-runner"
    directory.mkdir(parents=True, exist_ok=True)
    hosts = directory / "hosts.yml"
    body = "github.com:\n    users:\n        bot:\n"
    if token:
        body += f"            oauth_token: {SECRET}\n    oauth_token: {SECRET}\n"
    hosts.write_text(body + "    user: bot\n", encoding="utf-8")
    hosts.chmod(mode)
    return directory


# --- the declared table ------------------------------------------------------------------


def test_runners_table_defaults():
    runners = RunnersConfig()
    assert runners.repository == ""
    assert runners.unit_prefix == "org.vibey.runner"
    assert runners.install_dir == "~/.local/share/vibey-runner"
    assert runners.gh_config_dir == "~/.config/gh-runner"
    assert runners.launch_agents_dir == "~/Library/LaunchAgents"
    assert runners.require_ac is True
    assert runners.throttle_seconds == 120
    assert isinstance(runners, RunnersConfigInterface)


@pytest.mark.parametrize(
    ("runners", "platform", "expected"),
    [
        (
            {"repository": "a/b"},
            PlatformConfig(kind="github"),
            ("a/b", "https://github.com/a/b", ""),
        ),
        (
            {},
            PlatformConfig(kind="github", repository="o/r"),
            ("o/r", "https://github.com/o/r", ""),
        ),
        (
            {},
            PlatformConfig(kind="github", host="ghe.example", repository="o/r"),
            ("o/r", "https://ghe.example/o/r", ""),
        ),
        (
            {},
            PlatformConfig(kind="github"),
            (
                "",
                "",
                "runners.repository is empty and [platform] names no repository to derive it from",
            ),
        ),
        (
            {"repository": "a/b"},
            PlatformConfig(kind="forgejo"),
            (
                "",
                "",
                "the sovereign runner is a GitHub Actions runner; [platform] kind is forgejo",
            ),
        ),
    ],
)
def test_runners_registration_is_declared_or_derived(runners, platform, expected):
    assert RunnersConfig(**runners).registration(platform) == expected


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("repository", "not-a-slug"),
        ("repository", "o/r/extra"),
        ("unit_prefix", ""),
        ("unit_prefix", "has space"),
        ("install_dir", ""),
        ("install_dir", "relative/path"),
        ("gh_config_dir", "~/.config/gh"),
        ("gh_config_dir", "~/.config/gh/"),
        ("launch_agents_dir", ""),
        ("log_dir", "logs"),
        ("image", ""),
        ("runner_version", "latest"),
        ("container_model_url", "host.docker.internal:11434"),
        ("egress_gate", "yes"),
        ("egress_gate", 1),
        ("egress_name", ""),
        ("egress_name", "has space"),
        ("egress_network", "-bad"),
        ("egress_allow", []),
        ("egress_allow", ["*"]),
        ("egress_allow", ["*.com"]),
        ("egress_allow", ["com"]),
        ("egress_allow", ["a.*.example.com"]),
        ("egress_allow", ["bad host.com"]),
        ("egress_allow", ["UPPER.com"]),
        # A wildcard over hosts anyone can register is an exfiltration channel.
        ("egress_allow", ["productionresultssa*.blob.core.windows.net"]),
        ("egress_allow", ["*.blob.core.windows.net"]),
        ("egress_allow", ["*.windows.net"]),
        ("egress_allow", ["*.github.io"]),
        ("egress_allow", ["*.amazonaws.com"]),
        ("egress_allow", ["*.co.uk"]),
        ("egress_allow", ["*.com.au"]),
        ("egress_allow", ["x*.example.com"]),
        ("throttle_seconds", 5),
        ("throttle_seconds", 3601),
        ("max_failures", 0),
        ("launchd_settle_seconds", -1),
        ("launchd_settle_seconds", 601),
        ("launchd_settle_seconds", 1.5),
        ("launchd_settle_seconds", True),
        ("path", ""),
        ("systemd_user_dir", "units"),
        ("heartbeat_python", "bin/python"),
        ("heartbeat_log_dir", "logs"),
        ("heartbeat_scheduler", "cron"),
        ("heartbeat_interval_minutes", 721),
        ("heartbeat_interval_minutes", -1),
        ("heartbeat_interval_minutes", 1.5),
        ("heartbeat_interval_minutes", True),
    ],
)
def test_runners_invalid_fields_are_refused(field, value):
    with pytest.raises(ValueError, match=rf"^runners\.{field} "):
        RunnersConfig(**{field: value})


@pytest.mark.parametrize("spelling", ["absolute", "dotdot", "symlink", "xdg"])
def test_the_operators_own_gh_directory_is_refused_however_it_is_spelled(
    tmp_path, monkeypatch, spelling
):
    home = tmp_path / "home"
    (home / ".config/gh").mkdir(parents=True)
    (home / ".config/gh-runner").mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    if spelling == "absolute":
        declared = str(home / ".config/gh")
    elif spelling == "dotdot":
        declared = "~/.config/gh-runner/../gh"
    elif spelling == "symlink":
        (home / "link").symlink_to(home / ".config/gh")
        declared = str(home / "link")
    else:
        xdg = tmp_path / "xdg"
        (xdg / "gh").mkdir(parents=True)
        monkeypatch.setenv("XDG_CONFIG_HOME", str(xdg))
        declared = str(xdg / "gh")
    with pytest.raises(ValueError, match=r"^runners\.gh_config_dir .*not gh's default"):
        RunnersConfig(gh_config_dir=declared)
    assert RunnersConfig(gh_config_dir="~/.config/gh-runner").gh_config_dir


def test_the_render_refuses_the_operators_gh_directory_under_its_own_home(tmp_path):
    """Config load checks the invoking user's home; render checks the home it installs into."""
    cfg = _cfg(tmp_path, gh_config_dir=str(tmp_path / "home/.config/gh-runner/../gh"))
    plan, problem = _runner(tmp_path, cfg).render()
    assert plan is None
    assert problem.startswith("runners.gh_config_dir resolves to gh's default directory")


def test_a_toml_runners_table_loads(tmp_path):
    (tmp_path / ".vibey-gh.toml").write_text(
        "[runners]\n"
        'repository = "x/y"\n'
        'unit_prefix = "com.example.runner"\n'
        "require_ac = false\n"
        "throttle_seconds = 60\n",
        encoding="utf-8",
    )
    runners = InfrastructureGhConfig.load_config(tmp_path).runners
    assert (runners.repository, runners.unit_prefix) == ("x/y", "com.example.runner")
    assert (runners.require_ac, runners.throttle_seconds) == (False, 60)
    assert Finding._check_unknown_keys(tmp_path) == []


def test_a_stray_runners_key_is_named_by_doctor(tmp_path):
    (tmp_path / ".vibey-gh.toml").write_text('[runners]\nrepo = "x/y"\n', encoding="utf-8")
    assert [f.message for f in Finding._check_unknown_keys(tmp_path)] == [
        "[runners] repo is not a key vibey-gh reads; it is silently ignored"
    ]


def test_repository_declares_its_runner_registration():
    cfg = InfrastructureGhConfig.load_config(REPO_ROOT)
    slug, url, problem = cfg.runners.registration(cfg.platform)
    assert (slug, url, problem) == (
        "the-vibey-project/vibey",
        "https://github.com/the-vibey-project/vibey",
        "",
    )
    # The unit keeps the name the operator's LaunchAgent already has, so an install
    # replaces it in place rather than standing a second supervisor up beside it.
    assert cfg.runners.unit_prefix == "com.adammatthewsteinberger.vibey-runner"
    assert not [f for f in Finding._check_unknown_keys(REPO_ROOT) if "[runners]" in f.message]


# --- rendering ---------------------------------------------------------------------------


def test_the_plan_renders_the_supervisor_and_a_launch_agent_from_config(tmp_path):
    runner = _runner(tmp_path)
    plan = _plan(runner)
    home = tmp_path / "home"
    assert plan.label == "org.vibey.runner-r"
    assert (plan.repository, plan.repo_url) == ("o/r", "https://github.com/o/r")
    assert plan.plist == home / "Library/LaunchAgents/org.vibey.runner-r.plist"
    install = home / ".local/share/vibey-runner"
    assert [f.path for f in plan.files] == [
        plan.plist,
        install / "Dockerfile",
        install / "entrypoint.sh",
        install / "vibey-runner.sh",
        install / "egress" / "egress_gate.py",
        install / "egress" / "interfaces" / "egress_gate_interface.py",
    ]
    assert [f.executable for f in plan.files] == [False, False, True, True, False, False]
    agent = plistlib.loads(plan.files[0].text.encode("utf-8"))
    assert agent["Label"] == "org.vibey.runner-r"
    assert agent["ProgramArguments"] == [str(install / "vibey-runner.sh")]
    assert agent["WorkingDirectory"] == str(install)
    assert agent["EnvironmentVariables"] == {
        "VIBEY_REPO_URL": "https://github.com/o/r",
        "VIBEY_RUNNER_LABEL": "vibey-local-r",
        "VIBEY_RUNNER_IMAGE": "vibey-runner:latest",
        "VIBEY_OLLAMA_URL": "http://127.0.0.1:11434",
        # With the gate on, the container's model URL is the gate's forwarder, not the host.
        "VIBEY_CONTAINER_OLLAMA_URL": "http://vibey-egress:11434",
        "VIBEY_EGRESS_GATE": "1",
        "VIBEY_EGRESS_NAME": "vibey-egress",
        "VIBEY_EGRESS_NETWORK": "vibey-runner-net",
        "VIBEY_EGRESS_ALLOW": ",".join(RunnersConfig().egress_allow),
        "VIBEY_EGRESS_DIR": str(install / "egress"),
        "VIBEY_MODEL_UPSTREAM": "host.docker.internal:11434",
        "VIBEY_REQUIRE_AC": "1",
        "VIBEY_MAX_FAILURES": "5",
        "GH_CONFIG_DIR": str(home / ".config/gh-runner"),
        "PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin",
    }
    assert agent["RunAtLoad"] is True and agent["KeepAlive"] is True
    assert agent["ThrottleInterval"] == 120
    assert agent["StandardOutPath"] == str(home / "Library/Logs/org.vibey.runner-r.log")
    assert agent["StandardErrorPath"] == agent["StandardOutPath"]
    for rendered in plan.files:
        assert not re.search(r"__[A-Z_]+__", rendered.text), rendered.path
    assert isinstance(plan, RunnerPlan)
    assert isinstance(plan.files[0], RunnerFile)


def test_values_are_escaped_into_the_plist_not_spliced(tmp_path):
    cfg = _cfg(tmp_path, image="reg.example/a&b<c>:1", require_ac=False)
    agent = plistlib.loads(_plan(_runner(tmp_path, cfg)).files[0].text.encode("utf-8"))
    assert agent["EnvironmentVariables"]["VIBEY_RUNNER_IMAGE"] == "reg.example/a&b<c>:1"
    assert agent["EnvironmentVariables"]["VIBEY_REQUIRE_AC"] == "0"


def test_absolute_paths_are_kept_as_declared(tmp_path):
    cfg = _cfg(tmp_path, install_dir=str(tmp_path / "opt"), launch_agents_dir=str(tmp_path / "la"))
    plan = _plan(_runner(tmp_path, cfg))
    assert plan.plist == tmp_path / "la/org.vibey.runner-r.plist"
    (supervisor,) = [f for f in plan.files if f.path.name == "vibey-runner.sh"]
    assert supervisor.path == tmp_path / "opt/vibey-runner.sh"
    assert (tmp_path / "opt/egress/egress_gate.py") in [f.path for f in plan.files]


def test_the_repository_s_own_plan_names_the_live_repository(tmp_path):
    # The repository declares its CPU sovereign lane off (the paid review must not queue behind
    # it), and a runner is refused while the lane is off; so the plan is rendered with the lane
    # switched on, every other value being the repository's own.
    declared = InfrastructureGhConfig.load_config(REPO_ROOT)
    fallback = dataclasses.replace(declared.pr_automation.fallback, enabled=True)
    cfg = dataclasses.replace(
        declared, pr_automation=dataclasses.replace(declared.pr_automation, fallback=fallback)
    )
    plan = _plan(_runner(tmp_path, cfg))
    assert plan.label == "com.adammatthewsteinberger.vibey-runner-vibey"
    agent = plistlib.loads(plan.files[0].text.encode("utf-8"))
    env = agent["EnvironmentVariables"]
    assert env["VIBEY_REPO_URL"] == "https://github.com/the-vibey-project/vibey"
    assert env["VIBEY_RUNNER_LABEL"] == "vibey-local-vibey"


@pytest.mark.parametrize(
    ("cfg", "problem"),
    [
        (
            GhConfig(root=Path("."), platform=PlatformConfig(kind="github")),
            "runners.repository is empty and [platform] names no repository to derive it from",
        ),
        (
            GhConfig(
                root=Path("."),
                runners=RunnersConfig(repository="o/r"),
                pr_automation=PrAutomationConfig(
                    fallback=PrAutomationFallbackConfig(enabled=False)
                ),
                platform=PlatformConfig(kind="github"),
            ),
            (
                "[pr_automation.fallback] is disabled, so no workflow schedules onto a"
                " sovereign runner; enable it before installing one"
            ),
        ),
    ],
)
def test_an_underivable_plan_is_refused_with_its_reason(tmp_path, cfg, problem):
    assert _runner(tmp_path, cfg).render() == (None, problem)


def test_the_dockerfile_takes_its_runner_version_from_the_build_not_a_default():
    dockerfile = (SovereignRunner.TEMPLATES / "Dockerfile").read_text(encoding="utf-8")
    assert re.search(r"^ARG RUNNER_VERSION$", dockerfile, re.MULTILINE)
    assert "2.328.0" not in dockerfile


def test_the_image_installs_the_resolute_names_the_runner_itself_asks_for():
    """ubuntu:26.04 keeps the two names the 64-bit time_t transition gave (t64).

    Verified against packages.ubuntu.com/resolute, which lists liblttng-ust1t64, libssl3t64,
    libkrb5-3, zlib1g and libicu78. ci.yml's `linux-platform` job builds the image.
    """
    dockerfile = (SovereignRunner.TEMPLATES / "Dockerfile").read_text(encoding="utf-8")
    assert "\nFROM ubuntu:26.04\n" in dockerfile
    first = dockerfile.split("apt-get install -y --no-install-recommends", 1)[1]
    packages = set(first.split("&&", 1)[0].replace("\\", " ").split())
    assert {"libicu78", "liblttng-ust1t64", "libkrb5-3", "zlib1g", "libssl3t64"} <= packages
    assert not packages & {"liblttng-ust1", "libssl3", "libkrb5-3t64"}


def test_no_template_names_a_repository_or_a_person():
    """Nothing hard-coded (12.c): the supervisor reads everything from its unit."""
    for template in (
        t
        for t in SovereignRunner.TEMPLATES.rglob("*")
        if t.is_file() and "__pycache__" not in str(t)
    ):
        text = template.read_text(encoding="utf-8")
        body = "\n".join(text.splitlines()[2:])  # past the shebang and provenance line
        assert "adammatthewsteinberger" not in body, template.name
        assert "the-vibey-project" not in body, template.name


# --- install, check, next steps ----------------------------------------------------------


def test_install_writes_every_file_and_loads_nothing(tmp_path):
    launchctl = _Launchctl()
    runner = _runner(tmp_path, launchctl=launchctl)
    plan = _plan(runner)
    lines, ok = runner.install(plan, load=False)
    assert ok and lines == [f"wrote {f.path}" for f in plan.files]
    for rendered in plan.files:
        assert rendered.path.read_text(encoding="utf-8") == rendered.text
        assert bool(rendered.path.stat().st_mode & 0o111) is rendered.executable
    assert launchctl.calls == []


def test_install_with_load_replaces_the_running_agent(tmp_path):
    launchctl = _Launchctl({"bootout": (3, "No such process")})
    runner = _runner(tmp_path, launchctl=launchctl)
    plan = _plan(runner)
    lines, ok = runner.install(plan, load=True)
    assert ok
    assert launchctl.calls == [
        ("launchctl", "bootout", f"gui/{UID}/org.vibey.runner-r"),
        ("launchctl", "print", f"gui/{UID}/org.vibey.runner-r"),
        ("launchctl", "bootstrap", f"gui/{UID}", str(plan.plist)),
    ]
    assert lines[-1] == f"loaded org.vibey.runner-r from {plan.plist}"


def test_install_reports_a_load_that_launchd_refuses(tmp_path):
    launchctl = _Launchctl({"bootstrap": (5, "Input/output error")})
    runner = _runner(tmp_path, launchctl=launchctl)
    lines, ok = runner.install(_plan(runner), load=True)
    assert not ok
    assert lines[-1] == "launchctl bootstrap failed (exit 5): Input/output error"


class _Settling(_Launchctl):
    """A service launchd is still tearing down for `stopping` polls, then a bootstrap that
    answers 5 for `busy` attempts."""

    def __init__(self, stopping: int = 0, busy: int = 0) -> None:
        super().__init__()
        self.stopping, self.busy = stopping, busy

    def __call__(self, argv):
        self.calls.append(argv)
        if argv[1] == "print":
            self.stopping, loaded = max(self.stopping - 1, 0), self.stopping > 0
            return (0, "state = running") if loaded else (113, "Could not find service")
        if argv[1] == "bootstrap":
            self.busy, refused = max(self.busy - 1, 0), self.busy > 0
            return (5, "Input/output error") if refused else (0, "")
        return (0, "")


def _slow(tmp_path, launchctl, seconds: int):
    naps: list[float] = []
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    cfg = _cfg(tmp_path)
    runners = dataclasses.replace(cfg.runners, launchd_settle_seconds=seconds)
    runner = SovereignRunner(
        dataclasses.replace(cfg, runners=runners),
        home=home,
        uid=UID,
        launchctl=launchctl,
        gh=_GhStatus(),
        sleep=naps.append,
        platform="darwin",  # launchd settling: CI runs on Linux, which would pick systemd
    )
    return runner, naps


def test_install_waits_for_the_old_service_to_finish_stopping(tmp_path):
    launchctl = _Settling(stopping=3)
    runner, naps = _slow(tmp_path, launchctl, 60)
    lines, ok = runner.install(_plan(runner), load=True)
    assert ok and naps == [1, 1, 1]
    kinds = [call[1] for call in launchctl.calls]
    assert kinds == ["bootout", "print", "print", "print", "print", "bootstrap"]
    assert lines[-1].startswith("loaded org.vibey.runner-r")


def test_install_retries_a_bootstrap_that_answers_busy(tmp_path):
    launchctl = _Settling(busy=2)
    runner, naps = _slow(tmp_path, launchctl, 60)
    _, ok = runner.install(_plan(runner), load=True)
    assert ok and naps == [1, 1]
    assert [c[1] for c in launchctl.calls].count("bootstrap") == 3


def test_install_stops_waiting_when_the_settle_budget_is_spent(tmp_path):
    launchctl = _Settling(stopping=99, busy=99)
    runner, naps = _slow(tmp_path, launchctl, 4)
    lines, ok = runner.install(_plan(runner), load=True)
    assert not ok and naps == [1, 1, 1, 1]
    assert lines[-1] == "launchctl bootstrap failed (exit 5): Input/output error"
    assert [c[1] for c in launchctl.calls].count("bootstrap") == 1


def test_install_with_no_settle_budget_tries_once(tmp_path):
    launchctl = _Settling(stopping=5, busy=5)
    runner, naps = _slow(tmp_path, launchctl, 0)
    _, ok = runner.install(_plan(runner), load=True)
    assert not ok and naps == []
    assert [c[1] for c in launchctl.calls] == ["bootout", "bootstrap"]


def test_install_does_not_retry_a_refusal_that_is_not_busy(tmp_path):
    launchctl = _Launchctl({"bootstrap": (125, "Domain does not support specified action")})
    runner, naps = _slow(tmp_path, launchctl, 60)
    _, ok = runner.install(_plan(runner), load=True)
    assert not ok and naps == []
    assert [c[1] for c in launchctl.calls].count("bootstrap") == 1


def test_next_steps_are_the_exact_commands_in_order(tmp_path):
    runner = _runner(tmp_path)
    plan = _plan(runner)
    home = tmp_path / "home"
    steps = runner.next_steps(plan)
    gh_dir = home / ".config/gh-runner"
    login = (
        f"env -u GH_TOKEN -u GITHUB_TOKEN GH_CONFIG_DIR={gh_dir}"
        " gh auth login --hostname github.com --with-token --insecure-storage"
    )
    assert steps == [
        f"mkdir -m 700 -p {gh_dir}",
        login,
        (
            "docker build --build-arg RUNNER_VERSION=2.337.0 -t vibey-runner:latest"
            f" {home / '.local/share/vibey-runner'}"
        ),
        (
            f"launchctl bootout gui/{UID}/org.vibey.runner-r 2>/dev/null;"
            f" launchctl bootstrap gui/{UID} {plan.plist}"
        ),
        "vibey-gh runner check",
        (
            f"env -u GH_TOKEN -u GITHUB_TOKEN GH_CONFIG_DIR={gh_dir} gh api --hostname"
            " github.com repos/o/r/actions/runners --jq"
            " '.runners[] | {name, status, busy, labels: [.labels[].name]}'"
        ),
    ]


def test_next_steps_quote_every_path_for_the_shell(tmp_path):
    install = tmp_path / "Application Support/vibey runner"
    gh_dir = tmp_path / "my gh"
    agents = tmp_path / "Launch Agents"
    cfg = _cfg(
        tmp_path,
        install_dir=str(install),
        gh_config_dir=str(gh_dir),
        launch_agents_dir=str(agents),
        image="reg.example/it's:1",
    )
    runner = _runner(tmp_path, cfg)
    plan = _plan(runner)
    words = [shlex.split(step) for step in runner.next_steps(plan)]
    assert words[0] == ["mkdir", "-m", "700", "-p", str(gh_dir)]
    assert f"GH_CONFIG_DIR={gh_dir}" in words[1]
    assert words[2][-3:] == ["-t", "reg.example/it's:1", str(install)]
    assert words[3][-1] == str(plan.plist)
    assert f"GH_CONFIG_DIR={gh_dir}" in words[5] and words[5][-1].startswith(".runners[]")


def test_check_reports_missing_drift_and_the_credential_then_passes(tmp_path):
    gh = _GhStatus(0)
    runner = _runner(tmp_path, gh=gh)
    plan = _plan(runner)
    home = tmp_path / "home"
    gh_dir = home / ".config/gh-runner"
    missing = runner.check(plan)
    assert [f"missing: {f.path}" for f in plan.files] == missing[:-1]
    assert missing[-1].startswith(f"credential: {gh_dir} does not exist")
    runner.install(plan, load=False)
    _login(home)
    assert runner.check(plan) == []
    plan.files[0].path.write_text(plan.files[0].text + " ", encoding="utf-8")
    (supervisor,) = [f for f in plan.files if f.path.name == "vibey-runner.sh"]
    supervisor.path.chmod(0o644)
    assert runner.check(plan) == [
        f"drift: {plan.files[0].path}",
        f"not executable: {supervisor.path}",
    ]


@pytest.mark.parametrize(
    ("setup", "expected"),
    [
        ("no-hosts", "holds no gh login"),
        ("keyring", "the macOS keyring, which a LaunchAgent cannot read"),
        ("readable", "is readable by other users"),
    ],
)
def test_the_credential_check_names_what_is_wrong_and_never_the_token(tmp_path, setup, expected):
    runner = _runner(tmp_path)
    home = tmp_path / "home"
    if setup == "no-hosts":
        (home / ".config/gh-runner").mkdir(parents=True)
    else:
        _login(home, token=setup != "keyring", mode=0o644 if setup == "readable" else 0o600)
    (problem,) = runner.credential_problems(_plan(runner))
    assert expected in problem
    assert SECRET not in problem


def test_the_credential_is_usable_only_when_github_accepts_it(tmp_path, monkeypatch):
    monkeypatch.setenv("GH_TOKEN", "ambient")
    monkeypatch.setenv("GITHUB_TOKEN", "ambient")
    monkeypatch.setenv("GH_ENTERPRISE_TOKEN", "ambient")
    gh = _GhStatus(1)
    cfg = GhConfig(
        root=tmp_path,
        platform=PlatformConfig(kind="github", host="ghe.example"),
        runners=RunnersConfig(repository="o/r"),
    )
    runner = _runner(tmp_path, cfg, gh=gh)
    gh_dir = _login(tmp_path / "home")
    (problem,) = runner.credential_problems(_plan(runner))
    assert problem.startswith(f"the token in {gh_dir} is not accepted by ghe.example")
    assert SECRET not in problem
    ((argv, env),) = gh.calls
    assert argv == ("gh", "auth", "status", "--hostname", "ghe.example")
    assert env["GH_CONFIG_DIR"] == str(gh_dir)
    assert not {"GH_TOKEN", "GITHUB_TOKEN", "GH_ENTERPRISE_TOKEN"} & set(env)
    gh.code = 0
    assert runner.credential_problems(_plan(runner)) == []


def test_the_default_gh_seam_runs_gh_quietly_and_reports_its_status(tmp_path):
    runner = SovereignRunner(_cfg(tmp_path), home=tmp_path, uid=UID)
    assert runner._gh_status(("sh", "-c", "echo secret-output; exit 3"), {"PATH": "/bin"}) == 3
    assert runner._gh_status(("/nonexistent/gh-for-test",), {}) == 127


# --- cleanup and uninstall ---------------------------------------------------------------


def _agent(directory: Path, name: str, label: str | None, url: str | None) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    body: dict[str, object] = {}
    if label is not None:
        body["Label"] = label
    if url is not None:
        body["EnvironmentVariables"] = {"VIBEY_REPO_URL": url}
    path = directory / name
    path.write_bytes(plistlib.dumps(body))
    return path


def test_cleanup_lists_exactly_the_undeclared_agents_under_the_prefix(tmp_path):
    runner = _runner(tmp_path)
    plan = _plan(runner)
    agents = plan.plist.parent
    _agent(agents, plan.plist.name, plan.label, "https://github.com/o/r")
    old = _agent(agents, "org.vibey.runner-gone.plist", "org.vibey.runner-gone", "https://x/gone")
    base = _agent(agents, "org.vibey.runner.plist", "org.vibey.runner", None)
    _agent(agents, "org.vibey.runnerish.plist", "org.vibey.runnerish", None)
    _agent(agents, "org.vibey.local-authority.plist", "org.vibey.local-authority", None)
    (agents / "org.vibey.runner-broken.plist").write_text("not a plist", encoding="utf-8")
    (agents / "org.vibey.runner-notes.txt").write_text("", encoding="utf-8")
    strays = runner.strays(plan)
    assert strays == (
        LaunchAgentUnit(agents / "org.vibey.runner-broken.plist", "org.vibey.runner-broken", ""),
        LaunchAgentUnit(old, "org.vibey.runner-gone", "https://x/gone"),
        LaunchAgentUnit(base, "org.vibey.runner", ""),
    )
    assert isinstance(strays[0], LaunchAgentUnit)


def test_cleanup_is_a_dry_run_unless_applied(tmp_path):
    launchctl = _Launchctl()
    runner = _runner(tmp_path, launchctl=launchctl)
    plan = _plan(runner)
    old = _agent(plan.plist.parent, "org.vibey.runner-gone.plist", "org.vibey.runner-gone", "u")
    retired = tmp_path / "home/.local/share/vibey-runner/retired-units"
    lines = runner.remove(runner.strays(plan), apply=False)
    assert lines == [
        (
            f"would unload org.vibey.runner-gone (launchctl bootout gui/{UID}/org.vibey.runner-gone)"
            f" and move {old} to {retired / old.name} [serves u]"
        )
    ]
    assert old.exists() and launchctl.calls == []


def test_cleanup_applied_unloads_and_moves_aside_never_deletes(tmp_path):
    launchctl = _Launchctl({"bootout": (3, "Boot-out failed: 3: No such process")})
    runner = _runner(tmp_path, launchctl=launchctl)
    plan = _plan(runner)
    old = _agent(plan.plist.parent, "org.vibey.runner-gone.plist", "org.vibey.runner-gone", None)
    retired = tmp_path / "home/.local/share/vibey-runner/retired-units"
    lines = runner.remove(runner.strays(plan), apply=True)
    assert launchctl.calls == [("launchctl", "bootout", f"gui/{UID}/org.vibey.runner-gone")]
    assert lines == [
        "org.vibey.runner-gone was not loaded (launchctl: Boot-out failed: 3: No such process)",
        f"moved {old} to {retired / old.name}",
    ]
    assert not old.exists() and (retired / old.name).is_file()


def test_cleanup_never_overwrites_an_earlier_retired_copy(tmp_path):
    runner = _runner(tmp_path)
    plan = _plan(runner)
    agents = plan.plist.parent
    retired = tmp_path / "home/.local/share/vibey-runner/retired-units"
    first = _agent(agents, "org.vibey.runner-gone.plist", "org.vibey.runner-gone", "first")
    runner.remove(runner.strays(plan), apply=True)
    _agent(agents, first.name, "org.vibey.runner-gone", "second")
    dry = runner.remove(runner.strays(plan), apply=False)
    assert dry[0].endswith(f"to {retired / 'org.vibey.runner-gone.1.plist'} [serves second]")
    runner.remove(runner.strays(plan), apply=True)
    _agent(agents, first.name, "org.vibey.runner-gone", "third")
    runner.remove(runner.strays(plan), apply=True)
    urls = {
        path.name: plistlib.loads(path.read_bytes())["EnvironmentVariables"]["VIBEY_REPO_URL"]
        for path in retired.iterdir()
    }
    assert urls == {
        "org.vibey.runner-gone.plist": "first",
        "org.vibey.runner-gone.1.plist": "second",
        "org.vibey.runner-gone.2.plist": "third",
    }


def test_nothing_to_clean_says_so(tmp_path):
    runner = _runner(tmp_path)
    assert runner.remove((), apply=True) == ["nothing to remove"]


def test_uninstall_removes_the_declared_unit_and_only_the_files_it_wrote(tmp_path):
    launchctl = _Launchctl()
    runner = _runner(tmp_path, launchctl=launchctl)
    plan = _plan(runner)
    runner.install(plan, load=False)
    keep = (
        next(f for f in plan.files if f.path.name == "vibey-runner.sh").path.parent / "heartbeat-r"
    )
    keep.write_text("", encoding="utf-8")
    dry = runner.uninstall(plan, apply=False)
    assert dry[0].startswith("would unload org.vibey.runner-r")
    assert dry[1:] == [f"would delete {f.path}" for f in plan.files[1:]]
    assert all(f.path.exists() for f in plan.files)
    runner.uninstall(plan, apply=True)
    assert not any(f.path.exists() for f in plan.files)
    assert keep.exists()
    assert launchctl.calls == [("launchctl", "bootout", f"gui/{UID}/org.vibey.runner-r")]


def test_uninstall_of_nothing_installed_says_so(tmp_path):
    runner = _runner(tmp_path)
    assert runner.uninstall(_plan(runner), apply=True) == ["nothing to remove"]


def test_the_default_launchctl_runs_the_real_binary_without_a_shell(tmp_path):
    runner = SovereignRunner(_cfg(tmp_path), home=tmp_path, uid=UID)
    code, output = runner._launchctl(("/nonexistent/launchctl-for-test", "list"))
    assert code == 127 and "No such file" in output
    code, output = runner._launchctl(("sh", "-c", "echo out; echo err >&2; exit 4"))
    assert (code, output) == (4, "out\nerr")


def test_the_runner_satisfies_its_interface(tmp_path):
    assert isinstance(_runner(tmp_path), SovereignRunnerInterface)
    assert isinstance(RunnerFile(Path("x"), ""), RunnerFile)


# --- the command line --------------------------------------------------------------------


def _services() -> CliServices:
    """A heartbeat timer to which this test tree is not under a temporary directory."""
    return CliServices(heartbeat_timer=StandIn.over(HeartbeatTimer, temp_roots=lambda: ()))


def _repo(tmp_path: Path, monkeypatch, extra: str = "", gate_passes: bool = True) -> Path:
    """A main clone declaring a runner, and a heartbeat interpreter outside any checkout.

    `runner install` also installs the heartbeat timer, which refuses an interpreter under a
    temporary directory -- where the suite's scratch tree lives -- so that refusal is turned
    off here and tested on its own in `test_heartbeat_timer`. The timer also asks its own
    clone's pre-push gate to pass a synthetic heartbeat, and the stand-in interpreter here
    cannot answer it, so the gate answers "passed" here; `test_heartbeat_timer` drives the
    real gate."""
    repo = tmp_path / "repo"
    (repo / ".git").mkdir(parents=True)
    python = tmp_path / "tool" / "bin" / "python"
    python.parent.mkdir(parents=True)
    # It answers the origin probe and, for the clone's real pre-push gate, `push-scope`.
    scope = "echo carries-no-code" if gate_passes else "echo refused >&2; exit 2"
    python.write_text(
        f'#!/bin/sh\ncase "$*" in\n  *push-scope*) cat >/dev/null; {scope} ;;\n'
        "  *) echo /opt/vibey-tool/lib/vibey_gh ;;\nesac\n",
        encoding="utf-8",
    )
    python.chmod(0o755)
    (repo / ".vibey-gh.toml").write_text(
        '[platform]\nkind = "github"\n\n[runners]\nrepository = "o/r"\n'
        f'heartbeat_scheduler = "launchd"\nheartbeat_python = "{python}"\n' + extra,
        encoding="utf-8",
    )
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.chdir(repo)
    return home


def test_cli_install_writes_files_and_prints_the_next_commands(tmp_path, monkeypatch, capsys):
    home = _repo(tmp_path, monkeypatch)
    assert Cli.main(["runner", "install"], services=_services()) == 0
    out = capsys.readouterr().out
    plist = home / "Library/LaunchAgents/org.vibey.runner-r.plist"
    assert f"wrote {plist}" in out
    assert "nothing was loaded" in out
    assert "gh auth login --hostname github.com --with-token --insecure-storage" in out
    assert f"launchctl bootstrap gui/{os.getuid()} {plist}" in out
    assert "Administration: Read and write" in out
    assert plist.is_file()
    # The heartbeat timer comes with it: the runner is only offered while it beats.
    heartbeat = home / "Library/LaunchAgents/org.vibey.runner-heartbeat-r.plist"
    assert "the heartbeat timer:" in out and f"wrote {heartbeat}" in out
    assert heartbeat.is_file()


def test_cli_install_reports_a_heartbeat_that_could_not_be_installed(tmp_path, monkeypatch, capsys):
    """The runner is written whatever happens, but a heartbeat its gate refuses is reported on
    its own, with the command to run next, and the exit status says the lane is not offered."""
    home = _repo(tmp_path, monkeypatch, gate_passes=False)
    assert Cli.main(["runner", "install"], services=_services()) == 1
    captured = capsys.readouterr()
    assert (home / "Library/LaunchAgents/org.vibey.runner-r.plist").is_file()
    assert "the heartbeat timer:" in captured.out
    assert "the runner is installed, but its heartbeat timer is not" in captured.err
    assert "`vibey-gh heartbeat install`" in captured.err


def _fake_gh_on_path(tmp_path: Path, monkeypatch, code: int) -> None:
    bin_dir = tmp_path / "fake-gh"
    bin_dir.mkdir(exist_ok=True)
    (bin_dir / "gh").write_text(f"#!/bin/sh\necho {SECRET}\nexit {code}\n", encoding="utf-8")
    (bin_dir / "gh").chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}:{os.environ['PATH']}")


def test_cli_check_passes_after_install_and_login_then_catches_drift(tmp_path, monkeypatch, capsys):
    home = _repo(tmp_path, monkeypatch)
    assert Cli.main(["runner", "check"], services=_services()) == 1
    Cli.main(["runner", "install"], services=_services())
    _login(home)
    _fake_gh_on_path(tmp_path, monkeypatch, 1)
    capsys.readouterr()
    assert Cli.main(["runner", "check"], services=_services()) == 1
    captured = capsys.readouterr()
    assert "is not accepted by github.com" in captured.err
    assert SECRET not in captured.out + captured.err
    _fake_gh_on_path(tmp_path, monkeypatch, 0)
    assert Cli.main(["runner", "check"], services=_services()) == 0
    assert "vibey-gh runner: org.vibey.runner-r matches the tree" in capsys.readouterr().out
    plist = home / "Library/LaunchAgents/org.vibey.runner-r.plist"
    plist.write_text(plist.read_text(encoding="utf-8").replace("120", "121"), encoding="utf-8")
    assert Cli.main(["runner", "check"], services=_services()) == 1
    assert f"drift: {plist}" in capsys.readouterr().err


def test_cli_refuses_an_underivable_runner(tmp_path, monkeypatch, capsys):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / ".vibey-gh.toml").write_text('[platform]\nkind = "github"\n', encoding="utf-8")
    monkeypatch.chdir(repo)
    monkeypatch.setenv("HOME", str(tmp_path))
    assert Cli.main(["runner", "install"]) == 1
    assert "runners.repository is empty" in capsys.readouterr().err


def test_cli_cleanup_and_uninstall_are_dry_runs_by_default(tmp_path, monkeypatch, capsys):
    home = _repo(tmp_path, monkeypatch)
    agents = home / "Library/LaunchAgents"
    old = _agent(agents, "org.vibey.runner-gone.plist", "org.vibey.runner-gone", "u")
    assert Cli.main(["runner", "cleanup"], services=_services()) == 0
    out = capsys.readouterr().out
    assert "would unload org.vibey.runner-gone" in out
    assert "dry run: nothing was changed; pass --apply to do it" in out
    assert old.exists()
    Cli.main(["runner", "install"], services=_services())
    capsys.readouterr()
    assert Cli.main(["runner", "uninstall"], services=_services()) == 0
    assert "would delete" in capsys.readouterr().out


def test_cli_apply_goes_through_the_launchctl_seam(tmp_path, monkeypatch, capsys):
    home = _repo(tmp_path, monkeypatch)
    old = _agent(home / "Library/LaunchAgents", "org.vibey.runner-gone.plist", "x", None)
    launchctl = _Launchctl()
    args = argparse.Namespace(action="cleanup", apply=True, load=False, services=_services())
    assert Cli._runner(args, launchctl=launchctl) == 0
    assert launchctl.calls == [("launchctl", "bootout", f"gui/{os.getuid()}/x")]
    assert not old.exists()
    args = argparse.Namespace(action="install", apply=False, load=True, services=_services())
    assert Cli._runner(args, launchctl=launchctl) == 0
    assert "loaded org.vibey.runner-r" in capsys.readouterr().out
    refused = _Launchctl({"bootstrap": (5, "Input/output error")})
    assert Cli._runner(args, launchctl=refused, sleep=lambda _seconds: None) == 1
    assert "launchctl bootstrap failed (exit 5)" in capsys.readouterr().out


# --- the supervisor's refusals, driven through fake binaries -----------------------------

_FAKE = r"""#!/usr/bin/env bash
# Records the call and the credential-bearing environment it saw, then answers from files.
printf '%s|GH_CONFIG_DIR=%s|GH_TOKEN=%s|GITHUB_TOKEN=%s\n' "$(basename "$0") $*" \
  "${GH_CONFIG_DIR:-}" "${GH_TOKEN:-}" "${GITHUB_TOKEN:-}" >> "$FAKE_DIR/calls"
name=$(basename "$0")
case "$name $1" in
  "gh auth") exit "$(cat "$FAKE_DIR/auth_rc" 2>/dev/null || echo 0)" ;;
  "gh api")
    case "$*" in
      *registration-token*) cat "$FAKE_DIR/token" 2>/dev/null ;;
      *" -X DELETE "*) ;;
      *actions/runners) cat "$FAKE_DIR/runners.json" 2>/dev/null ;;
    esac
    exit 0 ;;
  "docker info") exit "$(cat "$FAKE_DIR/docker_rc" 2>/dev/null || echo 0)" ;;
  "docker image") exit 0 ;;
  "docker ps") exit 0 ;;
  "docker network")
    if [ "$2" = "inspect" ]; then
      # `-f {{.Internal}}` answers what the network IS; a plain inspect says whether it exists
      # (missing unless a test says otherwise).
      case " $* " in *" -f "*) cat "$FAKE_DIR/net_internal" 2>/dev/null || echo true; exit 0 ;; esac
      exit "$(cat "$FAKE_DIR/net_rc" 2>/dev/null || echo 1)"
    fi
    exit 0 ;;
  "docker rm") exit 0 ;;
  "docker inspect")
    # "<running> <network> <network> ...", as the supervisor's format string prints it.
    printf '%s %s\n' "$(cat "$FAKE_DIR/gate_running" 2>/dev/null || echo true)" \
      "$(cat "$FAKE_DIR/gate_networks" 2>/dev/null || echo "vibey-runner-net bridge")"
    exit 0 ;;
  "docker logs") cat "$FAKE_DIR/gate_logs" 2>/dev/null || echo "egress gate up: allow=[]"; exit 0 ;;
  "docker run")
    # The gate is started detached; only the job's own run records a token and honours run_mode.
    case " $* " in *" -d "*) exit "$(cat "$FAKE_DIR/gate_rc" 2>/dev/null || echo 0)" ;; esac
    printf 'RUNNER_TOKEN=%s\n' "${RUNNER_TOKEN:-}" >> "$FAKE_DIR/calls"
    case "$(cat "$FAKE_DIR/run_mode" 2>/dev/null)" in
      hang) exec sleep 30 ;;
      ok) exit 0 ;;
    esac
    exit 1 ;;
  "pmset -g") echo "Now drawing from 'AC Power'" ;;
esac
exit 0
"""

_ENV = {
    "VIBEY_REPO_URL": "https://github.com/o/r",
    "VIBEY_RUNNER_LABEL": "vibey-local-r",
    "VIBEY_RUNNER_IMAGE": "vibey-runner:test",
    "VIBEY_OLLAMA_URL": "http://127.0.0.1:1",
    "VIBEY_CONTAINER_OLLAMA_URL": "http://host.docker.internal:1",
    "VIBEY_REQUIRE_AC": "1",
    "VIBEY_MAX_FAILURES": "1",
    "VIBEY_CAFFEINATED": "1",
    # The legacy tests below drive the ungated path; the gate has tests of its own.
    "VIBEY_EGRESS_GATE": "0",
}


def _supervise(tmp_path: Path, *, gh_dir: Path | None, **env: str):
    base, fake = _harness(tmp_path, gh_dir=gh_dir, **env)
    done = subprocess.run(
        ["bash", str(SUPERVISOR)],
        env=base,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,  # the exit status IS the assertion
    )
    calls = (fake / "calls").read_text(encoding="utf-8") if (fake / "calls").exists() else ""
    return done.returncode, done.stdout + done.stderr, calls, fake


def _harness(tmp_path: Path, *, gh_dir: Path | None, **env: str) -> tuple[dict[str, str], Path]:
    if shutil.which("bash") is None:  # pragma: no cover - every supported host has bash
        pytest.skip("the supervisor is a bash script")
    fake = tmp_path / "fake"
    fake.mkdir(exist_ok=True)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    for name in ("gh", "docker", "curl", "pmset"):
        (bin_dir / name).write_text(_FAKE, encoding="utf-8")
        (bin_dir / name).chmod(0o755)
    # The supervisor branches on the kernel; the tests choose it, not the machine they run on.
    (bin_dir / "uname").write_text('#!/bin/sh\necho "${FAKE_OS:-Darwin}"\n', encoding="utf-8")
    (bin_dir / "uname").chmod(0o755)
    base = {
        "PATH": f"{bin_dir}:/usr/bin:/bin",
        "HOME": str(tmp_path),
        "FAKE_DIR": str(fake),
        "GH_TOKEN": "env-token-must-be-ignored",
        "GITHUB_TOKEN": "env-token-must-be-ignored",
        **_ENV,
    }
    if gh_dir is not None:
        base["GH_CONFIG_DIR"] = str(gh_dir)
    base.update(env)
    return base, fake


def test_the_supervisor_refuses_without_a_dedicated_config_dir(tmp_path):
    code, out, calls, _ = _supervise(tmp_path, gh_dir=None)
    assert code == 1
    assert "REFUSING TO START: GH_CONFIG_DIR is not set" in out
    assert "gh " not in calls  # never asked gh anything, so never reached the keyring


def test_the_supervisor_refuses_a_missing_config_dir_with_the_command_to_make_it(tmp_path):
    gh_dir = tmp_path / "nope"
    code, out, calls, _ = _supervise(tmp_path, gh_dir=gh_dir)
    assert code == 1
    assert f"{gh_dir} does not exist" in out
    assert f"GH_CONFIG_DIR={gh_dir} gh auth login --hostname github.com" in out
    assert "--with-token --insecure-storage" in out
    assert "gh " not in calls


@pytest.mark.parametrize(
    ("token", "mode", "expected"),
    [
        (False, 0o600, "the macOS keyring, which a LaunchAgent cannot read"),
        (True, 0o644, "is readable by other users"),
        (True, 0o640, "is readable by other users"),
    ],
)
def test_the_supervisor_refuses_a_credential_launchd_cannot_use(tmp_path, token, mode, expected):
    gh_dir = _login(tmp_path, token=token, mode=mode)
    code, out, calls, _ = _supervise(tmp_path, gh_dir=gh_dir)
    assert code == 1 and expected in out
    assert SECRET not in out
    assert "gh " not in calls


def test_the_supervisor_refuses_a_rejected_token(tmp_path):
    gh_dir = _login(tmp_path)
    (tmp_path / "fake").mkdir()
    (tmp_path / "fake/auth_rc").write_text("1", encoding="utf-8")
    code, out, calls, _ = _supervise(tmp_path, gh_dir=gh_dir)
    assert code == 1
    assert f"the token in {gh_dir} is not accepted by github.com" in out
    assert SECRET not in out
    # gh saw only the dedicated directory, and none of the ambient tokens.
    (auth,) = [line for line in calls.splitlines() if line.startswith("gh auth")]
    assert (
        auth
        == f"gh auth status --hostname github.com|GH_CONFIG_DIR={gh_dir}|GH_TOKEN=|GITHUB_TOKEN="
    )


def test_the_supervisor_refuses_to_start_without_docker(tmp_path):
    gh_dir = _login(tmp_path)
    (tmp_path / "fake").mkdir()
    (tmp_path / "fake/docker_rc").write_text("1", encoding="utf-8")
    code, out, _, _ = _supervise(tmp_path, gh_dir=gh_dir)
    assert code == 1 and "docker is not running" in out


def test_the_supervisor_refuses_a_missing_setting(tmp_path):
    code, out, calls, _ = _supervise(tmp_path, gh_dir=None, VIBEY_RUNNER_LABEL="")
    assert code == 1 and "VIBEY_RUNNER_LABEL is not set" in out
    assert calls == ""


def test_the_supervisor_stays_down_on_battery(tmp_path):
    # The shared fake pmset reports AC; an earlier directory on PATH overrides it here.
    battery = tmp_path / "battery"
    battery.mkdir()
    (battery / "pmset").write_text("#!/bin/sh\necho \"Now drawing from 'Battery Power'\"\n")
    (battery / "pmset").chmod(0o755)
    code, out, calls, _ = _supervise(
        tmp_path, gh_dir=_login(tmp_path), PATH=f"{battery}:{tmp_path / 'bin'}:/usr/bin:/bin"
    )
    assert code == 0 and "on battery power" in out
    assert "gh " not in calls


def test_the_supervisor_registers_with_the_dedicated_credential_only(tmp_path):
    gh_dir = _login(tmp_path)
    (tmp_path / "fake").mkdir()
    (tmp_path / "fake/token").write_text("REGTOKEN123\n", encoding="utf-8")
    code, out, calls, _ = _supervise(tmp_path, gh_dir=gh_dir)
    # The fake runner exits non-zero once, and VIBEY_MAX_FAILURES=1 stops the loop.
    assert code == 1 and "1 consecutive failures -- stopping" in out
    mint = [line for line in calls.splitlines() if "registration-token" in line]
    assert mint == [
        (
            "gh api --hostname github.com -X POST repos/o/r/actions/runners/registration-token"
            " --jq .token"
            f"|GH_CONFIG_DIR={gh_dir}|GH_TOKEN=|GITHUB_TOKEN="
        )
    ]
    (run,) = [line for line in calls.splitlines() if line.startswith("docker run")]
    assert "REGTOKEN123" not in run  # handed over by environment, not on the argv
    assert "--url" not in run and "RUNNER_REPOSITORY_URL=https://github.com/o/r" in run
    assert "RUNNER_TOKEN=REGTOKEN123" in calls
    assert "REGTOKEN123" not in out and SECRET not in out


def test_the_supervisor_names_the_permission_when_it_cannot_mint(tmp_path):
    code, out, _, _ = _supervise(tmp_path, gh_dir=_login(tmp_path))
    assert code == 1
    assert "Administration: Read and write" in out


def test_every_runners_key_is_documented_with_its_default():
    """The configuration page's `[runners]` table names every field the code reads."""
    import dataclasses

    docs = (Path(__file__).resolve().parents[3] / "docs" / "gh" / "configuration.md").read_text(
        encoding="utf-8"
    )
    section = docs.split("## `[runners]`", 1)[1].split("\n## ", 1)[0]
    documented = set(re.findall(r"^\| `([a-z_]+)` \|", section, re.MULTILINE))
    assert documented == {field.name for field in dataclasses.fields(RunnersConfig)}
    assert '`"~/.config/gh-runner"`' in section and "Administration: Read and write" in section


def test_the_runbook_and_the_code_name_the_same_permission():
    from vibey.infrastructure.gh.services.sovereign_runner import SovereignRunner

    runbook = REPO_ROOT / "docs" / "runbooks" / "sovereign-review-runner.md"
    if not runbook.is_file():  # pragma: no cover - the tenant tested outside the monorepo
        pytest.skip("the runbook lives in the vibey repository")
    text = runbook.read_text(encoding="utf-8")
    assert (
        SovereignRunner.PAT_PERMISSION in text
        and SovereignRunner.PAT_PERMISSION in SUPERVISOR.read_text(encoding="utf-8")
    )
    assert f"RUNNER_VERSION={RunnersConfig().runner_version}" in text


def _fake_files(tmp_path: Path, **files: str) -> None:
    fake = tmp_path / "fake"
    fake.mkdir(exist_ok=True)
    for name, text in files.items():
        (fake / name).write_text(text, encoding="utf-8")


@pytest.mark.parametrize("spelling", ["symlink", "dotdot", "xdg"])
def test_the_supervisor_refuses_the_operators_own_gh_directory(tmp_path, spelling):
    operator = _login(tmp_path).parent / "gh"
    operator.mkdir()
    (operator / "hosts.yml").write_text(f"github.com:\n    oauth_token: {SECRET}\n")
    (operator / "hosts.yml").chmod(0o600)
    extra: dict[str, str] = {}
    if spelling == "symlink":
        (tmp_path / "link").symlink_to(operator)
        gh_dir = tmp_path / "link"
    elif spelling == "dotdot":
        gh_dir = tmp_path / ".config/gh-runner/../gh"
    else:
        xdg = tmp_path / "xdg"
        xdg.mkdir()
        (xdg / "gh").symlink_to(tmp_path / ".config/gh-runner")
        gh_dir = tmp_path / ".config/gh-runner"
        extra["XDG_CONFIG_HOME"] = str(xdg)
    code, out, calls, _ = _supervise(tmp_path, gh_dir=gh_dir, **extra)
    assert code == 1 and "is gh's default directory" in out
    assert "gh " not in calls and SECRET not in out


def test_every_gh_call_names_the_configured_host(tmp_path):
    _fake_files(tmp_path, token="REGTOKEN123\n")
    code, _, calls, _ = _supervise(
        tmp_path, gh_dir=_login(tmp_path), VIBEY_REPO_URL="https://ghe.example/o/r"
    )
    assert code == 1
    gh_calls = [line.split("|")[0] for line in calls.splitlines() if line.startswith("gh ")]
    assert any("registration-token" in call for call in gh_calls)
    assert gh_calls and all("--hostname ghe.example" in call for call in gh_calls)


@pytest.mark.parametrize(
    ("label", "runners", "reaped"),
    [
        (
            "vibey-local",
            [
                (1, "offline", ["self-hosted", "vibey-local"]),
                (2, "offline", ["self-hosted", "vibey-local-other"]),
                (3, "online", ["vibey-local"]),
                (4, "offline", ["xvibey-local"]),
            ],
            {"1"},
        ),
        (
            'we"ird',
            [(7, "offline", ['we"ird']), (8, "offline", ["we"]), (9, "offline", ['we"irder'])],
            {"7"},
        ),
    ],
)
def test_the_supervisor_reaps_only_offline_runners_with_exactly_its_label(
    tmp_path, label, runners, reaped
):
    if shutil.which("jq", path="/usr/bin:/bin") is None:  # pragma: no cover - macOS ships jq
        pytest.skip("the supervisor filters runners with jq")
    body = {
        "runners": [
            {"id": i, "status": status, "labels": [{"name": n} for n in names]}
            for i, status, names in runners
        ]
    }
    _fake_files(tmp_path, token="REGTOKEN123\n", **{"runners.json": json.dumps(body)})
    code, _, calls, _ = _supervise(tmp_path, gh_dir=_login(tmp_path), VIBEY_RUNNER_LABEL=label)
    assert code == 1
    deleted = {
        line.split("|")[0].rsplit("/", 1)[1] for line in calls.splitlines() if " -X DELETE " in line
    }
    assert deleted == reaped


def _poll(path: Path, needle: str, seconds: float = 20.0) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if path.exists() and needle in path.read_text(encoding="utf-8"):
            return
        time.sleep(0.05)
    raise AssertionError(f"{needle!r} never appeared in {path}")  # pragma: no cover


@pytest.mark.parametrize("during", ["hang", "ok"])
def test_a_signal_stops_the_supervisor_without_registering_again(tmp_path, during):
    """TERM during `docker run` (hang) or during the pause after it (ok) ends the loop."""
    _fake_files(tmp_path, token="REGTOKEN123\n", run_mode=during)
    env, fake = _harness(tmp_path, gh_dir=_login(tmp_path), VIBEY_MAX_FAILURES="5")
    proc = subprocess.Popen(
        ["bash", str(SUPERVISOR)],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        _poll(fake / "calls", "docker run")
        time.sleep(0.3)  # into the `docker run` (hang) or the pause after it (ok)
        started = time.monotonic()
        proc.send_signal(signal.SIGTERM)
        out, _ = proc.communicate(timeout=15)
    finally:
        if proc.poll() is None:  # pragma: no cover - only when the assertion below fails
            proc.kill()
    assert proc.returncode == 143
    assert time.monotonic() - started < 4  # neither the 30s run nor the 5s pause was waited out
    calls = (fake / "calls").read_text(encoding="utf-8").splitlines()
    assert len([c for c in calls if "registration-token" in c]) == 1
    assert len([c for c in calls if c.startswith("docker run")]) == 1
    assert out.count("supervisor stopping") == 1


# --- the runners GitHub lists, read with the runner's own login ---------------------------


class _GhRead:
    """Records each gh argv and environment, and answers with one exit code and output."""

    def __init__(self, code: int = 0, out: str = "") -> None:
        self.code, self.out = code, out
        self.calls: list[tuple[tuple[str, ...], dict[str, str]]] = []

    def __call__(self, argv: tuple[str, ...], env: dict[str, str]) -> tuple[int, str]:
        self.calls.append((argv, env))
        return self.code, self.out


def _reader(tmp_path: Path, gh_read: _GhRead) -> SovereignRunner:
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    return SovereignRunner(_cfg(tmp_path), home=home, uid=UID, gh_read=gh_read)


def test_registered_runners_are_read_with_the_runners_own_login(tmp_path, monkeypatch):
    monkeypatch.setenv("GH_TOKEN", "ambient")
    monkeypatch.setenv("GITHUB_TOKEN", "ambient")
    online = '{"name":"a","status":"online","busy":true,"labels":["self-hosted","vibey-local-r"]}'
    offline = '{"name":"b","status":"offline","busy":false,"labels":["self-hosted"]}'
    gh = _GhRead(0, f"{online}\n\n{offline}\n")
    runner = _reader(tmp_path, gh)
    runners, problem = runner.registered_runners(_plan(runner))
    assert problem == ""
    assert runners == (
        RegisteredRunner("a", True, True, ("self-hosted", "vibey-local-r")),
        RegisteredRunner("b", False, False, ("self-hosted",)),
    )
    assert isinstance(runners[0], RegisteredRunner)
    ((argv, env),) = gh.calls
    assert argv[:6] == (
        "gh",
        "api",
        "--hostname",
        "github.com",
        "--paginate",
        "repos/o/r/actions/runners",
    )
    assert argv[-2] == "--jq" and argv[-1].endswith("| tojson")
    assert env["GH_CONFIG_DIR"] == str(tmp_path / "home/.config/gh-runner")
    assert "GH_TOKEN" not in env and "GITHUB_TOKEN" not in env


@pytest.mark.parametrize(
    "code, out, expected",
    [
        (1, "", "could not list the runners registered with o/r"),
        (0, "not json\n", "was not the JSON asked for"),
        (0, '{"name":"a"}\n', "was not the JSON asked for"),
    ],
)
def test_a_listing_that_could_not_be_read_is_a_problem_never_an_empty_answer(
    tmp_path, code, out, expected
):
    runner = _reader(tmp_path, _GhRead(code, out))
    runners, problem = runner.registered_runners(_plan(runner))
    assert runners == () and expected in problem


def test_the_default_gh_output_seam_keeps_stdout_and_drops_stderr(tmp_path):
    script = tmp_path / "gh"
    script.write_text("#!/bin/sh\necho listed\necho secret >&2\nexit 3\n", encoding="utf-8")
    script.chmod(0o755)
    assert SovereignRunner._gh_output((str(script),), dict(os.environ)) == (3, "listed\n")
    assert SovereignRunner._gh_output((str(tmp_path / "absent"),), {})[0] == 127


def test_cleanup_never_retires_the_declared_heartbeat_timer(tmp_path):
    runner = _runner(tmp_path)
    agents = tmp_path / "home/Library/LaunchAgents"
    ours = _agent(
        agents, "org.vibey.runner-heartbeat-r.plist", "org.vibey.runner-heartbeat-r", None
    )
    theirs = _agent(
        agents, "org.vibey.runner-heartbeat-gone.plist", "org.vibey.runner-heartbeat-gone", None
    )
    listed = [unit.path for unit in runner.strays(_plan(runner))]
    assert ours not in listed and theirs in listed
    assert SovereignRunner.heartbeat_label("org.vibey.runner", "o/r") == (
        "org.vibey.runner-heartbeat-r"
    )


# --- the egress gate: the job container has no route out but the gate --------------------


def _gated(tmp_path: Path, **env: str):
    """A supervised run with the gate on, its script installed, and a job that fails once."""
    egress = tmp_path / "egress"
    egress.mkdir(exist_ok=True)
    (egress / "egress_gate.py").write_text("# gate\n", encoding="utf-8")
    gh_dir = _login(tmp_path)
    (tmp_path / "fake").mkdir(exist_ok=True)
    (tmp_path / "fake/token").write_text("REGTOKEN123\n", encoding="utf-8")
    settings = {
        "VIBEY_EGRESS_GATE": "1",
        "VIBEY_EGRESS_NAME": "vibey-egress",
        "VIBEY_EGRESS_NETWORK": "vibey-runner-net",
        "VIBEY_EGRESS_ALLOW": "github.com,pypi.org",
        "VIBEY_EGRESS_DIR": str(egress),
        "VIBEY_MODEL_UPSTREAM": "host.docker.internal:11434",
        "VIBEY_EGRESS_WAIT": "1",
        **env,
    }
    return _supervise(tmp_path, gh_dir=gh_dir, **settings)


def _docker_lines(calls: str, prefix: str) -> list[str]:
    return [line for line in calls.splitlines() if line.startswith(prefix)]


def test_with_the_gate_on_the_job_has_a_network_with_no_route_out_and_no_host_gateway(tmp_path):
    code, out, calls, _ = _gated(tmp_path)
    assert code == 1 and "1 consecutive failures -- stopping" in out
    (job,) = [c for c in _docker_lines(calls, "docker run") if "--rm" in c]
    assert "--network vibey-runner-net" in job
    assert "--security-opt no-new-privileges" in job
    # The host is not on offer: not by name, not by gateway.
    assert "--add-host" not in job and "host-gateway" not in job
    # Everything outbound goes to the gate by name, and the model URL stays off the proxy.
    for variable in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy"):
        assert f"{variable}=http://vibey-egress:3128" in job
    assert "NO_PROXY=vibey-egress,localhost,127.0.0.1" in job
    assert "VIBEY_OLLAMA_URL=" not in job.replace("-e VIBEY_OLLAMA_URL", "")  # from the plist
    assert "REGTOKEN123" not in job


def test_the_gate_is_a_read_only_container_on_an_internal_network_that_joins_both(tmp_path):
    _, _, calls, _ = _gated(tmp_path)
    assert any(
        line.startswith("docker network create --internal") and "vibey-runner-net" in line
        for line in calls.splitlines()
    )
    (gate,) = [c for c in _docker_lines(calls, "docker run") if " -d " in f" {c} "]
    for flag in (
        "--name vibey-egress",
        "--read-only",
        "--cap-drop ALL",
        "--security-opt no-new-privileges",
        "--pids-limit 256",
        "--log-opt max-size=5m --log-opt max-file=3",
        "--add-host host.docker.internal:host-gateway",
        f"-v {tmp_path / 'egress'}:/egress:ro",
        "-e EGRESS_ALLOW=github.com,pypi.org",
        "-e EGRESS_MODEL_UPSTREAM=host.docker.internal:11434",
        "--entrypoint python3 vibey-runner:test /egress/egress_gate.py",
    ):
        assert flag in gate, flag
    # It starts on the default network and is then joined to the internal one.
    assert "--network" not in gate
    assert "docker network connect vibey-runner-net vibey-egress" in calls
    # And it is removed when the supervisor stops.
    assert calls.rstrip().splitlines()[-1].startswith("docker rm -f vibey-egress") or any(
        line.startswith("docker rm -f vibey-egress") for line in calls.splitlines()[-4:]
    )


def test_an_existing_internal_network_is_reused_not_recreated(tmp_path):
    (tmp_path / "fake").mkdir()
    (tmp_path / "fake/net_rc").write_text("0", encoding="utf-8")
    _, _, calls, _ = _gated(tmp_path)
    assert not any(line.startswith("docker network create") for line in calls.splitlines())


def test_a_gate_that_stopped_between_jobs_is_started_again(tmp_path):
    (tmp_path / "fake").mkdir()
    (tmp_path / "fake/gate_running").write_text("false", encoding="utf-8")
    _, out, calls, _ = _gated(tmp_path)
    assert "the egress gate stopped; starting it again" in out
    assert len([c for c in _docker_lines(calls, "docker run") if " -d " in f" {c} "]) == 2


@pytest.mark.parametrize(
    ("fake", "expected"),
    [
        ({"gate_rc": "1"}, "could not start the egress gate container vibey-egress"),
        ({"gate_logs": "Traceback: boom"}, "the egress gate did not come up: Traceback: boom"),
    ],
)
def test_the_supervisor_refuses_to_run_jobs_without_a_working_gate(tmp_path, fake, expected):
    (tmp_path / "fake").mkdir()
    for name, value in fake.items():
        (tmp_path / "fake" / name).write_text(value, encoding="utf-8")
    code, out, calls, _ = _gated(tmp_path)
    assert code == 1 and f"REFUSING TO START: {expected}" in out
    assert not [c for c in _docker_lines(calls, "docker run") if "--rm" in c]  # no job ran


def test_the_supervisor_refuses_a_gate_that_is_not_installed(tmp_path):
    code, out, calls, _ = _gated(tmp_path, VIBEY_EGRESS_DIR=str(tmp_path / "nowhere"))
    assert code == 1 and "the egress gate is not installed at" in out
    assert "gh " not in calls  # refused before it asked anything


def test_the_supervisor_names_the_missing_gate_setting(tmp_path):
    code, out, _, _ = _gated(tmp_path, VIBEY_EGRESS_ALLOW="")
    assert code == 1 and "VIBEY_EGRESS_ALLOW is not set while the egress gate is on" in out


def test_with_the_gate_off_the_job_is_ungated_and_says_so(tmp_path):
    gh_dir = _login(tmp_path)
    (tmp_path / "fake").mkdir(exist_ok=True)
    (tmp_path / "fake/token").write_text("REGTOKEN123\n", encoding="utf-8")
    _, _, calls, _ = _supervise(tmp_path, gh_dir=gh_dir)
    (job,) = _docker_lines(calls, "docker run")
    assert "--add-host host.docker.internal:host-gateway" in job
    assert "--network" not in job and "HTTPS_PROXY" not in job
    assert not any(line.startswith("docker network") for line in calls.splitlines())


def test_the_gate_settings_validate_and_default_to_the_hosts_a_job_needs():
    cfg = RunnersConfig()
    assert cfg.egress_gate is True and cfg.egress_name == "vibey-egress"
    assert cfg.model_url_in_container == "http://vibey-egress:11434"
    for host in ("github.com", "api.github.com", "*.githubusercontent.com", "pypi.org"):
        assert host in cfg.egress_allow
    # Nothing in the default list is a wildcard over a whole domain family or the host itself.
    for pattern in cfg.egress_allow:
        assert pattern.count("*") <= 1 and "docker" not in pattern and "localhost" not in pattern
    ungated = RunnersConfig(egress_gate=False)
    assert ungated.model_url_in_container == ungated.container_model_url
    # TOML hands a list through; it is held as a tuple.
    assert RunnersConfig(egress_allow=["a.example.com"]).egress_allow == ("a.example.com",)


def test_a_network_that_exists_but_is_not_internal_is_refused(tmp_path):
    # The isolation IS `--internal`; a network of the same name made by hand, or by an older
    # install, must not be trusted because it exists.
    (tmp_path / "fake").mkdir()
    (tmp_path / "fake/net_rc").write_text("0", encoding="utf-8")
    (tmp_path / "fake/net_internal").write_text("false", encoding="utf-8")
    code, out, calls, _ = _gated(tmp_path)
    assert code == 1 and "the docker network vibey-runner-net is not --internal" in out
    assert not [c for c in _docker_lines(calls, "docker run") if "--rm" in c]  # no job ran


def test_a_network_that_stops_being_internal_between_jobs_stops_the_jobs(tmp_path):
    # Checked again before every job, not only when the gate starts: here the first check
    # passes (the network is created) and the job-time check fails.
    (tmp_path / "fake").mkdir()
    (tmp_path / "fake/net_internal").write_text("false", encoding="utf-8")
    code, out, calls, _ = _gated(tmp_path)
    assert code == 1 and "is not --internal" in out
    assert not [c for c in _docker_lines(calls, "docker run") if "--rm" in c]


def test_a_gate_that_is_up_but_not_on_the_internal_network_is_started_again(tmp_path):
    (tmp_path / "fake").mkdir()
    (tmp_path / "fake/gate_networks").write_text("bridge", encoding="utf-8")
    _, out, calls, _ = _gated(tmp_path)
    assert "the egress gate stopped; starting it again" in out
    assert len([c for c in _docker_lines(calls, "docker run") if " -d " in f" {c} "]) == 2


def test_the_default_allowlist_has_no_name_an_attacker_can_register():
    # Found by a security review of #1496: `productionresultssa*.blob.core.windows.net` also
    # matched `productionresultssaz...`, a storage account name anyone can claim.
    allow = RunnersConfig().egress_allow
    assert not [p for p in allow if "*" in p and "blob" in p]
    assert all(f"productionresultssa{n}.blob.core.windows.net" in allow for n in range(20))
    # Every wildcard left is a whole first label over a domain that is not shared hosting.
    for pattern in (p for p in allow if "*" in p):
        assert pattern.startswith("*.") and pattern.count("*") == 1
    assert RunnersConfig(egress_allow=["*.githubusercontent.com", "*.example.org"]).egress_allow


# --- the systemd half (Linux) ------------------------------------------------------------


def _linux(tmp_path: Path, cfg: GhConfig | None = None, launchctl=None) -> SovereignRunner:
    return _runner(tmp_path, cfg, launchctl=launchctl, platform="linux")


def _unit(plan: RunnerPlan) -> str:
    return plan.plist.read_text(encoding="utf-8") if plan.plist.is_file() else plan.files[0].text


def test_a_linux_plan_renders_a_systemd_user_unit_from_config(tmp_path):
    plan = _plan(_linux(tmp_path))
    home = tmp_path / "home"
    assert plan.scheduler == "systemd"
    assert plan.plist == home / ".config/systemd/user/org.vibey.runner-r.service"
    assert plan.log == home / ".local/state/vibey-gh/org.vibey.runner-r.log"
    parsed = configparser.ConfigParser(strict=False, interpolation=None)
    parsed.read_string(plan.files[0].text)
    supervisor = home / ".local/share/vibey-runner/vibey-runner.sh"
    assert parsed["Service"]["ExecStart"].strip('"') == str(supervisor)
    assert parsed["Service"]["Restart"] == "always"
    assert parsed["Service"]["RestartSec"] == "120"
    assert parsed["Service"]["StandardOutput"] == f"append:{plan.log}"
    assert parsed["Install"]["WantedBy"] == "default.target"


def test_the_systemd_unit_sets_every_variable_the_plist_sets(tmp_path):
    agent = plistlib.loads(_plan(_runner(tmp_path)).files[0].text.encode())
    unit = _plan(_linux(tmp_path)).files[0].text
    found = dict(
        line.removeprefix('Environment="').removesuffix('"').split("=", 1)
        for line in unit.splitlines()
        if line.startswith("Environment=")
    )
    assert found == agent["EnvironmentVariables"]


def test_systemd_values_are_quoted_not_spliced(tmp_path):
    cfg = _cfg(tmp_path, install_dir="/srv/a 100%", log_dir="/var/log/b 5%")
    unit = _plan(_linux(tmp_path, cfg)).files[0].text
    assert 'ExecStart="/srv/a 100%%/vibey-runner.sh"' in unit
    assert "WorkingDirectory=/srv/a 100%%\n" in unit
    assert "StandardOutput=append:/var/log/b 5%%/org.vibey.runner-r.log" in unit


@pytest.mark.parametrize("platform", ["darwin", "linux"])
def test_no_placeholder_survives_either_scheduler(tmp_path, platform):
    plan = _plan(_runner(tmp_path, platform=platform))
    assert not re.search(r"__[A-Z_]+__", plan.files[0].text)


def test_a_declared_scheduler_beats_the_platform(tmp_path):
    cfg = _cfg(tmp_path, heartbeat_scheduler="systemd")
    assert _plan(_runner(tmp_path, cfg, platform="darwin")).scheduler == "systemd"


def test_a_platform_with_no_scheduler_is_refused(tmp_path):
    plan, problem = _runner(tmp_path, platform="win32").render()
    assert plan is None
    assert problem == (
        "the sovereign runner is a launchd agent (macOS) or a systemd user service (Linux);"
        " this platform is win32: set [runners] heartbeat_scheduler"
    )


def test_check_reports_missing_and_drift_for_the_systemd_unit_then_passes(tmp_path):
    runner = _linux(tmp_path)
    plan = _plan(runner)
    assert f"missing: {plan.plist}" in runner.check(plan)
    lines, done = runner.install(plan, load=False)
    assert done and f"wrote {plan.plist}" in lines and plan.log.parent.is_dir()
    _login(tmp_path / "home")
    assert runner.check(plan) == []
    plan.plist.write_text("edited\n", encoding="utf-8")
    assert runner.check(plan) == [f"drift: {plan.plist}"]


def test_systemd_next_steps_print_and_never_run(tmp_path):
    systemctl = _Launchctl()
    runner = _linux(tmp_path, launchctl=systemctl)
    plan = _plan(runner)
    steps = "\n".join(runner.next_steps(plan))
    assert "systemctl --user daemon-reload" in steps
    assert "systemctl --user enable --now org.vibey.runner-r.service" in steps
    assert "systemctl --user restart org.vibey.runner-r.service" in steps
    assert 'loginctl enable-linger "$USER"' in steps
    assert "launchctl" not in steps
    assert systemctl.calls == []


def test_systemd_install_with_load_uses_systemctl(tmp_path):
    systemctl = _Launchctl()
    runner = _linux(tmp_path, launchctl=systemctl)
    plan = _plan(runner)
    lines, done = runner.install(plan, load=True)
    assert done
    assert systemctl.calls == [
        ("systemctl", "--user", "daemon-reload"),
        ("systemctl", "--user", "enable", "--now", "org.vibey.runner-r.service"),
        ("systemctl", "--user", "restart", "org.vibey.runner-r.service"),
    ]
    assert lines[-1] == f"loaded org.vibey.runner-r from {plan.plist}"


def test_systemd_install_reports_a_load_systemd_refuses(tmp_path):
    systemctl = _Launchctl({"--user": (1, "no bus")})
    runner = _linux(tmp_path, launchctl=systemctl)
    lines, done = runner.install(_plan(runner), load=True)
    assert not done
    assert lines[-1] == "systemctl --user daemon-reload failed (exit 1): no bus"


def test_systemd_uninstall_disables_the_unit_and_moves_it_aside(tmp_path):
    systemctl = _Launchctl()
    runner = _linux(tmp_path, launchctl=systemctl)
    plan = _plan(runner)
    runner.install(plan, load=False)
    dry = runner.uninstall(plan, apply=False)
    assert systemctl.calls == [] and plan.plist.is_file()
    assert dry[0].startswith("would disable org.vibey.runner-r.service")
    lines = runner.uninstall(plan, apply=True)
    assert ("systemctl", "--user", "disable", "--now", "org.vibey.runner-r.service") in (
        systemctl.calls
    )
    assert not plan.plist.exists()
    retired = tmp_path / "home/.local/share/vibey-runner/retired-units" / plan.plist.name
    assert retired.is_file() and f"moved {plan.plist} to {retired}" in lines


def test_systemd_uninstall_says_when_the_unit_was_not_running(tmp_path):
    systemctl = _Launchctl({"--user": (1, "not loaded")})
    runner = _linux(tmp_path, launchctl=systemctl)
    plan = _plan(runner)
    runner.install(plan, load=False)
    lines = runner.uninstall(plan, apply=True)
    assert lines[0] == "org.vibey.runner-r.service was not disabled (systemctl: not loaded)"


def test_cli_cleanup_under_systemd_says_it_looks_for_launchd_agents_only(
    tmp_path, monkeypatch, capsys
):
    repo = _repo(tmp_path, monkeypatch)
    config = tmp_path / "repo/.vibey-gh.toml"
    config.write_text(config.read_text().replace('"launchd"', '"systemd"'), encoding="utf-8")
    assert repo and Cli.main(["runner", "cleanup"]) == 1
    assert "launchd agents only" in capsys.readouterr().err


def test_the_supervisor_on_linux_uses_neither_caffeinate_nor_pmset(tmp_path):
    env, fake = _harness(
        tmp_path,
        gh_dir=_login(tmp_path),
        FAKE_OS="Linux",
        VIBEY_POWER_SUPPLY_DIR=str(tmp_path / "no-supplies"),
    )
    del env["VIBEY_CAFFEINATED"]
    inhibit = tmp_path / "bin" / "systemd-inhibit"
    inhibit.write_text(
        '#!/bin/sh\necho "systemd-inhibit $*" >> "$FAKE_DIR/calls"\n'
        'while [ "${1#--}" != "$1" ]; do shift; done\nexec "$@"\n',
        encoding="utf-8",
    )
    inhibit.chmod(0o755)
    done = subprocess.run(
        ["bash", str(SUPERVISOR)],
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    calls = (fake / "calls").read_text(encoding="utf-8")
    assert "systemd-inhibit --what=idle:sleep" in calls
    assert "pmset" not in calls
    assert "supervisor starting" in done.stdout


def test_the_supervisor_on_linux_runs_without_an_inhibitor_and_says_so(tmp_path):
    env, _ = _harness(
        tmp_path,
        gh_dir=_login(tmp_path),
        FAKE_OS="Linux",
        VIBEY_POWER_SUPPLY_DIR=str(tmp_path / "no-supplies"),
    )
    del env["VIBEY_CAFFEINATED"]
    refusing = tmp_path / "bin" / "systemd-inhibit"
    refusing.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    refusing.chmod(0o755)
    done = subprocess.run(
        ["bash", str(SUPERVISOR)],
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert "no sleep inhibitor" in done.stdout
    assert "supervisor starting" in done.stdout


@pytest.mark.parametrize(("online", "stays_down"), [("0", True), ("1", False)])
def test_the_supervisor_reads_mains_power_from_sysfs_on_linux(tmp_path, online, stays_down):
    mains = tmp_path / "supplies" / "AC"
    mains.mkdir(parents=True)
    (mains / "type").write_text("Mains\n", encoding="utf-8")
    (mains / "online").write_text(f"{online}\n", encoding="utf-8")
    code, out, calls, _ = _supervise(
        tmp_path,
        gh_dir=_login(tmp_path),
        FAKE_OS="Linux",
        VIBEY_POWER_SUPPLY_DIR=str(tmp_path / "supplies"),
    )
    assert ("on battery power" in out) is stays_down
    assert ("gh " in calls) is not stays_down


def test_install_of_a_plan_with_no_log_makes_no_log_directory(tmp_path):
    runner = _linux(tmp_path)
    plan = dataclasses.replace(_plan(runner), log=None)
    _, done = runner.install(plan, load=False)
    assert done and not (tmp_path / "home/.local/state").exists()
