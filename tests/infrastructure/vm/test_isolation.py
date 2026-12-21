# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import pytest

from vibey.infrastructure.engine.models.vm_runtime_unavailable import VmRuntimeUnavailable
from vibey.infrastructure.engine.services.container_isolation import ContainerIsolation
from vibey.infrastructure.engine.services.vm_engine_launcher import VmEngineLauncher
from vibey.infrastructure.engine.services.vm_isolation import VmIsolation


async def _runner(argv: list[str]) -> tuple[int, str, str]:
    return 0, "", ""


def _raw(**extra: object) -> dict[str, object]:
    return {"level": "vm", "vm_template": "ubuntu-lts", "egress": ["github.com"], **extra}


def _installed(_: str) -> str | None:
    return "/usr/bin/limactl"


def test_a_vm_record_builds_a_launcher() -> None:
    launcher = VmIsolation.launcher_from(_raw(vm_cpus=4), runner=_runner, which=_installed)
    assert isinstance(launcher, VmEngineLauncher)


def test_the_container_reader_hands_a_vm_level_to_the_vm_reader(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("shutil.which", _installed)
    isolation = ContainerIsolation.from_config({"isolation": _raw()}, runner=_runner)
    assert isolation._launcher is not None  # noqa: SLF001


def test_absent_tooling_stops_the_worker_before_any_session(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("shutil.which", lambda _: None)
    with pytest.raises(VmRuntimeUnavailable, match="was not found"):
        ContainerIsolation.from_config({"isolation": _raw(vm_limactl="nolima")})


@pytest.mark.parametrize(
    ("override", "message"),
    [
        ({"vm_template": ""}, "vm_template is required"),
        ({"vm_template": 3}, "vm_template is required"),
        ({"vm_template": "--x"}, "not a Lima template"),
        ({"vm_limactl": ""}, "vm_limactl"),
        ({"vm_limactl": "-h"}, "vm_limactl"),
        ({"vm_limactl": 4}, "vm_limactl"),
        ({"vm_cpus": 0}, "vm_cpus"),
        ({"vm_memory_gib": True}, "vm_memory_gib"),
        ({"vm_disk_gib": "9"}, "vm_disk_gib"),
        ({"egress": "x"}, "egress must be a list"),
        ({"egress": ["*"]}, "isolation.egress"),
    ],
)
def test_a_bad_record_is_refused(override: dict[str, object], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        VmIsolation.launcher_from(_raw(**override), runner=_runner, which=_installed)


def test_an_unknown_level_still_has_no_runtime() -> None:
    with pytest.raises(ValueError, match="has no runtime: use worktree, container or vm"):
        ContainerIsolation.from_config({"isolation": {"level": "chroot"}})
