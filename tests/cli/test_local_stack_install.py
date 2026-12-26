# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Bare `vibey install` installs the local stack; flags narrow or extend it (#685)."""

from __future__ import annotations

from typing import Any

import pytest
from typer.testing import CliRunner, Result

from tests.fakes.gpu import FixedGpuProbe
from tests.fakes.host import FakeCommandExecutor
from tests.fakes.local_stack import FakeLocalStackFactory
from vibey.bootstrap.engine.services.local_stack_composition import LocalStackComposition
from vibey.cli.engine.controllers.main import Main
from vibey.cli.engine.services.cli_composition import CliComposition
from vibey.cli.engine.services.install_command import InstallCommand
from vibey.cli.engine.services.interfaces.install_command_interface import (
    InstallCommandInterface,
)
from vibey.cli.engine.services.interfaces.local_stack_presenter_interface import (
    LocalStackPresenterInterface,
)
from vibey.cli.engine.services.local_stack_presenter import LocalStackPresenter
from vibey.domain.engine.models.dependency_report import DependencyReport
from vibey.domain.engine.models.dependency_state import DependencyState
from vibey.domain.engine.models.gpu_vendor import GpuVendor
from vibey.domain.engine.models.host_os import HostOs
from vibey.domain.engine.models.local_stack_report import LocalStackReport
from vibey.domain.engine.services.local_stack_catalogue import LocalStackCatalogue
from vibey.infrastructure.engine.services.host_package_runner import HostPackageRunner

DEFAULT_KEYS = tuple(s.key for s in LocalStackCatalogue().resolve(HostOs.MACOS))


def _mac(**kwargs: Any) -> FakeLocalStackFactory:
    return FakeLocalStackFactory(HostOs.MACOS, label="macOS", **kwargs)


def _install(factory: object, *args: str, input: str | None = None) -> Result:
    return CliRunner().invoke(
        Main.app,
        ["install", *args],
        obj=CliComposition(local_stack=factory),  # type: ignore[arg-type]
        input=input,
        env={"VIBEY_OLLAMA_MODEL": "", "VIBEY_SOVEREIGN_MODEL": ""},
    )


def test_bare_install_installs_the_default_stack_in_order() -> None:
    factory = _mac()
    res = _install(factory)
    assert res.exit_code == 0, res.output
    assert factory.built == [DEFAULT_KEYS]
    assert factory.installs == 1
    assert res.output.startswith("host: macOS\n")
    assert res.output.rstrip().endswith("all ready")


def test_a_failed_dependency_exits_one_with_its_fix() -> None:
    res = _install(_mac(states={"valkey": DependencyState.FAILED}))
    assert res.exit_code == 1
    assert "fix: vibey install --only valkey" in res.output
    assert f"1 of {len(DEFAULT_KEYS)} not ready" in res.output


@pytest.mark.parametrize(
    ("args", "keys"),
    [
        (("--only", "docker"), ("docker",)),
        (("--only", "docker", "--only", "git"), ("docker", "git")),
        (("--only", "docker", "--with", "helm"), ("docker", "helm")),
        (("--rabbitmq",), ("rabbitmq",)),
        (("--ollama",), ("ollama", "model")),
        (("--ollama", "--rabbitmq"), ("rabbitmq", "ollama", "model")),
        (("--postgres", "--rabbitmq"), ("postgres", "rabbitmq")),
    ],
)
def test_only_with_and_the_aliases_narrow_the_selection(
    args: tuple[str, ...], keys: tuple[str, ...]
) -> None:
    factory = _mac()
    res = _install(factory, *args)
    assert res.exit_code == 0, res.output
    assert factory.built == [keys]


def test_with_a_group_extends_the_default_and_pulls_in_what_it_needs() -> None:
    factory = _mac()
    assert _install(factory, "--with", "cluster").exit_code == 0
    assert set(factory.built[0]) == {*DEFAULT_KEYS, "helm", "kubectl", "minikube"}


def test_an_unknown_name_is_a_usage_error_listing_the_known_ones() -> None:
    factory = _mac()
    res = _install(factory, "--only", "no-such-dependency")
    assert res.exit_code == 2
    assert "known: postgres" in res.output
    assert factory.built == []


def test_no_model_never_builds_the_model_installer() -> None:
    factory = _mac(states={"model": DependencyState.MISSING})
    res = _install(factory, "--no-model")
    assert res.exit_code == 0, res.output
    assert "model" not in factory.built[0]


def test_the_model_name_reaches_the_factory() -> None:
    factory = _mac()
    assert _install(factory, "--model-name", "qwen3:8b").exit_code == 0
    assert factory.models == ["qwen3:8b"]


@pytest.mark.parametrize(
    ("answer", "pulled"), [("y\n", True), ("n\n", False), ("", False)], ids=["y", "n", "eof"]
)
def test_the_model_pull_asks_first_and_honours_the_answer(answer: str, pulled: bool) -> None:
    factory = _mac(states={"model": DependencyState.MISSING})
    res = _install(factory, input=answer)
    assert "Pull the local model hf.co/" in res.output and "12.1 GB" in res.output
    assert ("model" in factory.built[-1]) is pulled
    assert factory.installs == 1
    declined = "model: not pulling" in res.output
    assert declined is not pulled
    if declined:
        assert "vibey install --only model" in res.output


def test_an_unknown_model_says_its_size_is_unknown() -> None:
    factory = _mac(states={"model": DependencyState.MISSING})
    res = _install(factory, "--model-name", "m:1", input="n\n")
    assert "Pull the local model m:1 (download size unknown)?" in res.output


def test_yes_skips_the_question() -> None:
    factory = _mac(states={"model": DependencyState.MISSING})
    res = _install(factory, "--yes")
    assert "Pull the local model" not in res.output
    assert "model" in factory.built[-1]


def test_a_model_already_there_is_not_asked_about() -> None:
    assert "Pull the local model" not in _install(_mac()).output


def test_check_reports_without_installing() -> None:
    factory = _mac()
    res = _install(factory, "--check")
    assert res.exit_code == 0, res.output
    assert factory.installs == 0 and factory.checks == 1
    failing = _mac(states={"git": DependencyState.MISSING})
    assert _install(failing, "--check").exit_code == 1
    assert failing.installs == 0


def test_a_non_default_host_points_at_postgres() -> None:
    factory = FakeLocalStackFactory(None, label="Plan 9")
    res = _install(factory)
    assert res.exit_code == 1
    assert res.output == (
        "Plan 9 is not a default OS for `vibey install` (Arch Linux, Fedora, macOS); "
        "`vibey install --postgres` still installs PostgreSQL here\n"
    )
    assert factory.built == []


def test_a_named_dependency_still_runs_on_a_non_default_host() -> None:
    factory = FakeLocalStackFactory(None, label="Plan 9", blocked="never consulted")
    assert _install(factory, "--only", "git").exit_code == 0


def test_a_precondition_stops_before_installing() -> None:
    factory = _mac(blocked="Homebrew is not installed")
    res = _install(factory)
    assert res.exit_code == 1
    assert res.output == "Homebrew is not installed\n"
    assert factory.installs == 0


def test_nothing_selected_says_so() -> None:
    command = InstallCommand(_mac(), catalogue=LocalStackCatalogue(()))
    assert command.run() == (["nothing to install"], 0)


def test_the_database_and_model_targets_do_not_mix_with_stack_flags() -> None:
    res = _install(_mac(), "--database", "--check")
    assert res.exit_code == 2
    assert "--database" in res.output


def test_a_bogus_ollama_variant_exits_two() -> None:
    executor = FakeCommandExecutor(on_path=("pacman",))
    composition = LocalStackComposition(
        executor=executor,
        environ={"VIBEY_OLLAMA_VARIANT": "ollama-magic"},
        packages=HostPackageRunner(
            executor, platform="linux", os_release="ID=arch\n", effective_uid=0, user="alice"
        ),
        gpu_probe=FixedGpuProbe((GpuVendor.NONE,)),
    )
    res = _install(composition, "--only", "ollama")
    assert res.exit_code == 2, res.output
    assert "ollama-cuda" in res.output
    assert not [c for c in executor.calls if c[:2] == ("pacman", "-S")]


def test_the_presenter_prints_fixes_hints_and_a_summary() -> None:
    report = LocalStackReport(
        "macOS",
        (
            DependencyReport("a", DependencyState.READY, "fine"),
            DependencyReport("b", DependencyState.FAILED, "broke", fix="do this"),
        ),
    )
    assert LocalStackPresenter().lines(report, {"a": "export A=1", "b": "unused"}) == [
        "host: macOS",
        f"{'a':<16} {'READY':<14} fine",
        f"{'':<16} then: export A=1",
        f"{'b':<16} {'FAILED':<14} broke",
        f"{'':<16} fix: do this",
        "1 of 2 not ready",
    ]


def test_hints_come_from_the_catalogue() -> None:
    assert "then: export VIBEY_BUS_AMQP_URL=" in _install(_mac(), "--rabbitmq").output


def test_the_with_help_names_every_opt_in() -> None:
    assert InstallCommand.with_help() == (
        "Add an opt-in dependency or group: claude, cloud, cluster, codex, editor, gh, helm, "
        "kubectl, minikube, openstack-cli, paid-editor, paid-engine, toolchain, vscode, "
        "vscode-paid"
    )


def test_the_command_and_presenter_satisfy_their_interfaces() -> None:
    assert isinstance(InstallCommand(_mac()), InstallCommandInterface)
    assert isinstance(LocalStackPresenter(), LocalStackPresenterInterface)
