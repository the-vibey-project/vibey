# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""On Arch the stack installs the Ollama build that matches the GPU (#617)."""

from __future__ import annotations

import pytest

from tests.fakes.gpu import FixedGpuProbe
from tests.fakes.host import FakeCommandExecutor
from tests.fakes.recording_opener import RecordingOpener
from vibey.application.engine.services.interfaces.dependency_installer_interface import (
    DependencyInstallerInterface,
)
from vibey.bootstrap.engine.services.local_stack_composition import LocalStackComposition
from vibey.domain.engine.models.dependency_report import DependencyReport
from vibey.domain.engine.models.dependency_state import DependencyState
from vibey.domain.engine.models.gpu_vendor import GpuVendor
from vibey.domain.engine.models.host_os import HostOs
from vibey.domain.engine.services.local_stack_catalogue import LocalStackCatalogue
from vibey.infrastructure.engine.models.host_packages_command_result import (
    HostPackagesCommandResult,
)
from vibey.infrastructure.engine.services.host_package_runner import HostPackageRunner
from vibey.infrastructure.engine.services.interfaces.reasoned_installer_interface import (
    ReasonedInstallerInterface,
)
from vibey.infrastructure.engine.services.interfaces.sysfs_gpu_probe_interface import (
    SysfsGpuProbeInterface,
)
from vibey.infrastructure.engine.services.reasoned_installer import ReasonedInstaller


class _RaisingGpuProbe(SysfsGpuProbeInterface):
    def vendors(self) -> tuple[GpuVendor, ...]:
        raise AssertionError("the GPU must not be probed here")


def _host(executor: FakeCommandExecutor, os_id: str, platform: str = "linux") -> HostPackageRunner:
    return HostPackageRunner(
        executor,
        platform=platform,
        os_release=f"ID={os_id}\n",
        effective_uid=0,
        user="alice",
    )


def _composition(
    executor: FakeCommandExecutor,
    probe: SysfsGpuProbeInterface,
    *,
    os_id: str = "arch",
    platform: str = "linux",
    environ: dict[str, str] | None = None,
) -> LocalStackComposition:
    return LocalStackComposition(
        executor=executor,
        environ={} if environ is None else environ,
        packages=_host(executor, os_id, platform),
        opener=RecordingOpener(),
        gpu_probe=probe,
    )


def _missing_packages() -> FakeCommandExecutor:
    return FakeCommandExecutor(
        on_path=("pacman",),
        responses={("pacman", "-Q"): HostPackagesCommandResult(1)},
    )


def _installed_packages(
    composition: LocalStackComposition, executor: FakeCommandExecutor
) -> tuple[str, ...]:
    specs = LocalStackCatalogue().resolve(composition.host(), only=("ollama",))
    composition.build(specs, model="m:1").install()
    (call,) = [c for c in executor.calls if c[:2] == ("pacman", "-S")]
    return call[4:]


@pytest.mark.parametrize(
    ("vendors", "package"),
    [
        ((GpuVendor.NVIDIA,), "ollama-cuda"),
        ((GpuVendor.AMD,), "ollama-rocm"),
        ((GpuVendor.INTEL,), "ollama-vulkan"),
        ((GpuVendor.NONE,), "ollama"),
    ],
)
def test_arch_installs_the_build_for_the_gpu(vendors: tuple[GpuVendor, ...], package: str) -> None:
    executor = _missing_packages()
    composition = _composition(executor, FixedGpuProbe(vendors))
    assert _installed_packages(composition, executor) == (package,)
    arch = LocalStackCatalogue().get("ollama").arch
    assert arch is not None and arch.package.names == ("ollama",)


def test_the_override_wins_over_the_detected_gpu() -> None:
    executor = _missing_packages()
    composition = _composition(
        executor,
        FixedGpuProbe((GpuVendor.NVIDIA,)),
        environ={"VIBEY_OLLAMA_VARIANT": "ollama-vulkan"},
    )
    assert _installed_packages(composition, executor) == ("ollama-vulkan",)


def test_an_override_that_is_no_variant_is_refused_naming_the_allowed_ones() -> None:
    composition = _composition(
        FakeCommandExecutor(on_path=()),
        FixedGpuProbe((GpuVendor.NONE,)),
        environ={"VIBEY_OLLAMA_VARIANT": "ollama-magic"},
    )
    specs = LocalStackCatalogue().resolve(HostOs.ARCH, only=("ollama",))
    with pytest.raises(ValueError, match="ollama, ollama-cuda, ollama-rocm, ollama-vulkan"):
        composition.build(specs, model="m:1")


@pytest.mark.parametrize(("os_id", "platform"), [("fedora", "linux"), ("", "darwin")])
def test_other_systems_never_probe_the_gpu(os_id: str, platform: str) -> None:
    executor = FakeCommandExecutor(on_path=())
    composition = _composition(executor, _RaisingGpuProbe(), os_id=os_id, platform=platform)
    specs = LocalStackCatalogue().resolve(composition.host(), only=("ollama",))
    composition.build(specs, model="m:1").check()


def test_the_report_names_why_that_build_was_chosen() -> None:
    composition = _composition(FakeCommandExecutor(on_path=()), FixedGpuProbe((GpuVendor.AMD,)))
    specs = LocalStackCatalogue().resolve(HostOs.ARCH, only=("ollama",))
    report = composition.build(specs, model="m:1").check().reports[0]
    assert report.detail.startswith("detected amd GPU; ")


class _Installer(DependencyInstallerInterface):
    key = "ollama"

    def check(self) -> DependencyReport:
        return DependencyReport(self.key, DependencyState.MISSING, "not installed", fix="f")

    def install(self) -> DependencyReport:
        return DependencyReport(self.key, DependencyState.READY, "installed", changed=True)


def test_the_reason_prefixes_both_answers_and_changes_nothing_else() -> None:
    wrapped = ReasonedInstaller(_Installer(), "because")
    assert isinstance(wrapped, ReasonedInstallerInterface)
    assert wrapped.key == "ollama"
    assert wrapped.check() == DependencyReport(
        "ollama", DependencyState.MISSING, "because; not installed", fix="f"
    )
    assert wrapped.install() == DependencyReport(
        "ollama", DependencyState.READY, "because; installed", changed=True
    )
