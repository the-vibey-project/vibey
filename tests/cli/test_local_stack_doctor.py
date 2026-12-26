# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey doctor`'s local-stack section (#686): read-only, and never the reason doctor fails."""

from __future__ import annotations

import json

from typer.testing import CliRunner, Result

from tests.fakes.local_stack import FakeLocalStackFactory
from vibey.cli.engine.controllers.main import Main
from vibey.cli.engine.services.cli_composition import CliComposition
from vibey.cli.engine.services.interfaces.local_stack_doctor_interface import (
    LocalStackDoctorInterface,
)
from vibey.cli.engine.services.local_stack_doctor import LocalStackDoctor
from vibey.domain.engine.models.dependency_state import DependencyState
from vibey.domain.engine.models.host_os import HostOs


def test_a_default_os_gets_one_line_per_dependency_and_never_postgres_twice() -> None:
    factory = FakeLocalStackFactory(states={"ollama": DependencyState.MISSING})
    lines = LocalStackDoctor(factory, environ={"VIBEY_OLLAMA_MODEL": "m:1"}).lines()

    assert factory.models == ["m:1"]
    assert factory.installs == 0 and factory.checks == 1
    assert "postgres" not in factory.built[0]
    assert len(lines) == len(factory.built[0])
    missing = next(line for line in lines if " stack:ollama " in line)
    assert missing.startswith("WARN ") and missing.endswith("(fix: vibey install --only ollama)")
    assert all(line.startswith("PASS stack:") for line in lines if line != missing)


def test_another_os_gets_one_line_and_nothing_is_built() -> None:
    factory = FakeLocalStackFactory(None, label="Plan 9")
    assert LocalStackDoctor(factory, environ={}).lines() == [
        "local stack: Plan 9 is not a default OS (Arch Linux, Fedora, macOS); "
        "only PostgreSQL is checked"
    ]
    assert factory.built == []


def test_the_model_defaults_to_the_sovereign_one() -> None:
    factory = FakeLocalStackFactory(HostOs.MACOS)
    LocalStackDoctor(factory, environ={}).lines()
    assert factory.models[0].startswith("hf.co/")


def test_the_doctor_satisfies_its_interface() -> None:
    assert isinstance(LocalStackDoctor(FakeLocalStackFactory()), LocalStackDoctorInterface)


def _doctor(factory: FakeLocalStackFactory, *args: str) -> Result:
    return CliRunner().invoke(Main.app, ["doctor", *args], obj=CliComposition(local_stack=factory))


def test_doctor_shows_the_section_after_postgresql_and_never_changes_the_exit_code() -> None:
    # Compared with the same host unchecked, not with 0: doctor's other sections judge
    # this machine's database and engines.
    baseline = _doctor(FakeLocalStackFactory(None))
    res = _doctor(FakeLocalStackFactory(states={"ollama": DependencyState.MISSING}))

    assert res.exit_code == baseline.exit_code, res.output
    assert res.output.index("postgresql") < res.output.index("stack:ollama")


def test_json_doctor_reports_each_dependency_as_a_check() -> None:
    res = _doctor(FakeLocalStackFactory(states={"ollama": DependencyState.MISSING}), "--json")

    checks = {c["name"]: c for c in json.loads(res.stdout)["checks"]}
    assert checks["stack:ollama"]["mark"] == "WARN"


def test_the_default_composition_builds_the_real_factory_and_runs_nothing() -> None:
    from vibey.bootstrap.engine.services.local_stack_composition import LocalStackComposition

    with CliComposition.default_local_stack(None):
        assert isinstance(CliComposition().local_stack, LocalStackComposition)


def test_a_refused_setting_is_a_warning_not_a_traceback() -> None:
    factory = FakeLocalStackFactory(refusal="ollama variant 'x' is not one of ollama")
    assert LocalStackDoctor(factory, environ={}).lines() == [
        "WARN local-stack ollama variant 'x' is not one of ollama"
    ]
