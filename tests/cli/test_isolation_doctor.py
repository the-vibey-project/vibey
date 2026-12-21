# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey doctor`'s isolation section, with a scripted runtime in place of a daemon."""

from collections.abc import Callable, Mapping
from pathlib import Path

import pytest

from vibey.cli.engine.interfaces.isolation_doctor_interface import IsolationDoctorInterface
from vibey.cli.engine.isolation_doctor import ISOLATION_DOCTOR, IsolationDoctor
from vibey.domain.engine.config import ConfigError

CONTAINER: dict[str, object] = {
    "isolation": {
        "level": "container",
        "image": "job:1",
        "gate_image": "py:3",
        "egress": ["api.anthropic.com"],
    }
}


class Runtime:
    """Answers `<runtime> <verb> ...` from a table of verb -> (code, out, err)."""

    def __init__(self, **answers: tuple[int, str, str]) -> None:
        self.answers = {
            "info": (0, "ok", ""),
            "image": (0, "", ""),
            "run": (0, "/usr/bin/claudeloop", ""),
            "logs": (0, "egress gate up: allow=[]", ""),
            "network": (0, "true", ""),
            "rm": (0, "", ""),
            "connect": (0, "", ""),
            **answers,
        }
        self.calls: list[list[str]] = []
        self.probe_code = 7

    async def __call__(self, argv: list[str]) -> tuple[int, str, str]:
        self.calls.append(argv)
        if argv[1] == "run" and "python3" in argv and "--rm" in argv:
            return self.probe_code, "", ""
        if argv[1] == "run" and "--rm" in argv and "sh" in argv:
            return self.answers["run"]
        if argv[1] == "run":
            return 0, "", ""
        return self.answers.get(argv[1], (0, "", ""))


def _doctor(
    config: Mapping[str, object] | Callable[[], Mapping[str, object]],
    runtime: Runtime | None = None,
) -> tuple[IsolationDoctor, Runtime]:
    runtime = runtime or Runtime()
    source = config if callable(config) else (lambda: config)
    # No waiting for a gate: a test that needs one to come up has it come up at once.
    return IsolationDoctor(
        config=source, runner=runtime, runtime="docker", gate_wait_seconds=1
    ), runtime


def test_the_default_is_a_pass_that_says_what_it_means() -> None:
    lines, ok = _doctor({})[0].doctor_lines()
    assert ok and lines[0].startswith("OK ") and "worktree" in lines[0]


def test_it_is_the_declared_interface() -> None:
    assert isinstance(ISOLATION_DOCTOR, IsolationDoctorInterface)


def test_a_level_with_no_runtime_fails() -> None:
    lines, ok = _doctor({"isolation": {"level": "vm"}})[0].doctor_lines()
    assert not ok and "vm" in lines[0] and lines[0].startswith("FAIL")


def test_a_bad_config_fails_with_its_message() -> None:
    def broken() -> Mapping[str, object]:
        raise ConfigError("isolation.egress", "nope")

    lines, ok = _doctor(broken)[0].doctor_lines()
    assert not ok and "isolation.egress" in lines[0] and "nope" in lines[0]


def test_a_bad_egress_rule_fails_before_any_container_is_touched() -> None:
    config = {"isolation": {**CONTAINER["isolation"], "egress": ["*"]}}  # type: ignore[dict-item]
    doctor, runtime = _doctor(config)
    lines, ok = doctor.doctor_lines()
    assert not ok and "egress" in lines[0]
    assert runtime.calls == []


def test_a_working_setup_passes_every_probe_and_cleans_up() -> None:
    doctor, runtime = _doctor(CONTAINER)
    lines, ok = doctor.doctor_lines()
    assert ok, lines
    text = "\n".join(lines)
    for expected in (
        "docker answers",
        "job image job:1 is present",
        "gate image py:3 is present",
        "claudeloop is on the job image's PATH",
        "egress gate comes up",
        "cannot reach 1.1.1.1:443",
    ):
        assert expected in text
    assert runtime.calls[-2][1:3] == ["rm", "-f"] and runtime.calls[-1][1:3] == ["network", "rm"]


def test_a_dead_daemon_stops_at_the_first_probe() -> None:
    doctor, runtime = _doctor(CONTAINER, Runtime(info=(1, "", "Cannot connect to the daemon")))
    lines, ok = doctor.doctor_lines()
    assert not ok and len(lines) == 1 and "does not answer" in lines[0]
    assert "Cannot connect" in lines[0]


def test_missing_images_are_named_with_the_command_that_fixes_them() -> None:
    doctor, _ = _doctor(CONTAINER, Runtime(image=(1, "", "no such image")))
    lines, ok = doctor.doctor_lines()
    assert not ok
    assert any("docker pull job:1" in line for line in lines)
    assert any("docker pull py:3" in line for line in lines)


def test_an_image_without_the_engine_binary_fails() -> None:
    doctor, _ = _doctor(CONTAINER, Runtime(run=(1, "", "")))
    lines, ok = doctor.doctor_lines()
    assert not ok and "not on the job image's PATH" in lines[-1]


def test_a_gate_that_never_comes_up_fails_and_is_still_removed() -> None:
    runtime = Runtime(logs=(0, "", ""))
    doctor = IsolationDoctor(
        config=lambda: CONTAINER, runner=runtime, runtime="docker", gate_wait_seconds=0
    )
    lines, ok = doctor.doctor_lines()
    assert not ok and "did not come up" in lines[-1]
    assert runtime.calls[-2][1:3] == ["rm", "-f"]


def test_a_network_that_is_not_internal_fails() -> None:
    doctor, _ = _doctor(CONTAINER, Runtime(network=(0, "false", "")))
    lines, ok = doctor.doctor_lines()
    assert not ok and "did not come up" in lines[-1]


def test_a_route_out_is_a_failure() -> None:
    runtime = Runtime()
    runtime.probe_code = 0
    lines, ok = _doctor(CONTAINER, runtime)[0].doctor_lines()
    assert not ok and "REACHED 1.1.1.1:443" in lines[-1]


def test_a_probe_that_could_not_run_is_unknown_not_a_pass() -> None:
    runtime = Runtime()
    runtime.probe_code = 125
    lines, ok = _doctor(CONTAINER, runtime)[0].doctor_lines()
    assert ok and lines[-1].startswith("UNKNOWN") and "exit 125" in lines[-1]


def test_an_exception_is_unknown_and_never_breaks_doctor() -> None:
    def boom() -> Mapping[str, object]:
        raise RuntimeError("disk on fire")

    lines, ok = _doctor(boom)[0].doctor_lines()
    assert ok and lines[0].startswith("UNKNOWN") and "disk on fire" in lines[0]


def test_it_reads_the_folders_vibey_toml(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "vibey.toml").write_text(
        '[isolation]\nlevel = "container"\nimage = "job:1"\ngate_image = "py:3"\n'
    )
    monkeypatch.chdir(tmp_path)
    assert IsolationDoctor._folder_config()["isolation"]["image"] == "job:1"  # type: ignore[index]
    monkeypatch.chdir(tmp_path / ".")
    (tmp_path / "vibey.toml").unlink()
    assert IsolationDoctor._folder_config() == {}


def test_the_runtime_defaults_to_the_one_on_path(monkeypatch: pytest.MonkeyPatch) -> None:
    from vibey.infrastructure.engine.container import runtime as module

    monkeypatch.setattr(
        module.shutil, "which", lambda name: "/bin/podman" if name == "podman" else None
    )
    runtime = Runtime()
    doctor = IsolationDoctor(config=lambda: CONTAINER, runner=runtime)
    lines, ok = doctor.doctor_lines()
    assert ok and runtime.calls[0][0] == "podman"
