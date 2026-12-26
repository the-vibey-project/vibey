# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`LocalStackComposition`: each catalogue entry gets its installer (#681)."""

from __future__ import annotations

from pathlib import Path

from tests.fakes.host import FakeCommandExecutor
from tests.fakes.local_stack import FakeLocalStackFactory
from tests.fakes.recording_opener import RecordingOpener
from vibey.application.engine.services.interfaces.local_stack_factory_interface import (
    LocalStackFactoryInterface,
)
from vibey.bootstrap.engine.services.interfaces.local_stack_composition_interface import (
    LocalStackCompositionInterface,
)
from vibey.bootstrap.engine.services.local_stack_composition import LocalStackComposition
from vibey.domain.engine.models.dependency_state import DependencyState
from vibey.domain.engine.models.host_os import HostOs
from vibey.domain.engine.services.local_stack_catalogue import LocalStackCatalogue
from vibey.infrastructure.engine.services.host_package_runner import HostPackageRunner
from vibey.infrastructure.engine.services.postgres_local_service import PostgresLocalService


def _arch(executor: FakeCommandExecutor) -> HostPackageRunner:
    return HostPackageRunner(
        executor, platform="linux", os_release="ID=arch\n", effective_uid=1000, user="alice"
    )


def _composition(
    executor: FakeCommandExecutor, *replies: object, environ: dict[str, str] | None = None
) -> LocalStackComposition:
    postgres = PostgresLocalService(
        command_runner=lambda _argv: None,  # type: ignore[arg-type,return-value]
        which=lambda _name: None,
    )
    return LocalStackComposition(
        executor=executor,
        environ={} if environ is None else environ,
        postgres=postgres,
        packages=_arch(executor),
        opener=RecordingOpener(*replies),  # type: ignore[arg-type]
    )


def test_building_and_composing_run_nothing() -> None:
    executor = FakeCommandExecutor(on_path=())
    composition = _composition(executor)
    composition.build(LocalStackCatalogue().resolve(HostOs.ARCH), model="m:1")
    assert executor.calls == []


def test_check_runs_only_queries_and_probes_for_every_default_dependency() -> None:
    executor = FakeCommandExecutor(on_path=("sudo",))
    specs = LocalStackCatalogue().resolve(HostOs.ARCH)
    report = _composition(executor, {"models": []}).build(specs, model="m:1").check()

    assert [r.key for r in report.reports] == [s.key for s in specs]
    states = {r.key: r.state for r in report.reports}
    assert states["postgres"] == DependencyState.MISSING
    assert states["model"] == DependencyState.MISSING
    assert report.host_label == "Arch Linux"
    assert not any("-S" in call or "install" in call for call in executor.calls)


def test_the_model_is_asked_of_the_configured_ollama() -> None:
    specs = LocalStackCatalogue().resolve(HostOs.ARCH, only=("model",))
    composition = _composition(
        FakeCommandExecutor(on_path=("ollama",)),
        b"not json",
        environ={"VIBEY_OLLAMA_URL": "http://box.test:1"},
    )
    reports = composition.build(specs, model="m:1").check().reports
    assert "http://box.test:1" in reports[-1].detail


def test_host_questions_are_delegated_to_the_package_runner(tmp_path: Path) -> None:
    release = tmp_path / "os-release"
    release.write_text("ID=arch\n")
    executor = FakeCommandExecutor(on_path=())
    composition = LocalStackComposition(executor=executor, os_release_path=release, environ={})
    runner = HostPackageRunner.for_this_host(executor, os_release_path=release, environ={})
    assert composition.host() == runner.host()
    assert composition.host_label() == runner.host_label()
    assert composition.precondition() == runner.precondition()


def test_the_composition_and_the_fake_serve_the_factory_port() -> None:
    composition = _composition(FakeCommandExecutor(on_path=()))
    assert isinstance(composition, LocalStackCompositionInterface)
    assert isinstance(composition, LocalStackFactoryInterface)
    assert isinstance(FakeLocalStackFactory(), LocalStackFactoryInterface)
