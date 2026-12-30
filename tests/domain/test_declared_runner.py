# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`[gates] test_command`, `working_directory` and `services`: what a project says about how
its own tests run, and what follows from it."""

import pytest

from vibey.domain.engine.models.declared_runner import DeclaredRunner
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.verification_spec import VerificationSpec
from vibey.domain.engine.models.work_item import WorkItem
from vibey.domain.engine.services.declared_runner_rules import DeclaredRunnerRules
from vibey.domain.engine.services.plan_reference_checker import PlanReferenceChecker

BACKEND = {
    "gates": {
        "test_command": "uv run pytest",
        "working_directory": "backend/",
        "services": ["postgres"],
        "env_allow": ["TEST_DATABASE_URL"],
    }
}


def _item(*commands: str, hints: tuple[str, ...] = ()) -> WorkItem:
    return WorkItem(
        item_id="ws",
        title="skeleton",
        acceptance_ids=("AC-1",),
        depends_on=(),
        est_effort=Effort.LOW,
        files_touched_hint=hints,
        verification=VerificationSpec(commands=commands, criteria_checked=("AC-1",)),
    )


def test_it_is_read_from_the_gates_table() -> None:
    runner = DeclaredRunner.from_config(BACKEND)

    assert runner.test_command == "uv run pytest"
    assert runner.working_directory == "backend"
    assert runner.services == ("postgres",)
    assert runner.env_allow == ("TEST_DATABASE_URL",)
    assert runner.declared


@pytest.mark.parametrize("config", [{}, {"gates": {"timeout_seconds": 5}}])
def test_a_project_that_declares_nothing_keeps_the_defaults(config: dict[str, object]) -> None:
    runner = DeclaredRunner.from_config(config)

    assert not runner.declared
    assert DeclaredRunnerRules().violations(runner, (_item("pytest tests/x.py"),)) == ()


@pytest.mark.parametrize(
    ("gates", "key"),
    [
        ({"test_command": ""}, "test_command"),
        ({"test_command": 3}, "test_command"),
        ({"test_command": "uv 'run"}, "test_command"),
        ({"working_directory": "/abs"}, "working_directory"),
        ({"working_directory": "../up"}, "working_directory"),
        ({"working_directory": 3}, "working_directory"),
        ({"services": "postgres"}, "services"),
        ({"services": [""]}, "services"),
    ],
)
def test_a_bad_declaration_is_refused_by_name(gates: dict[str, object], key: str) -> None:
    with pytest.raises(ValueError, match=f"gates.{key}"):
        DeclaredRunner.from_config({"gates": gates})


@pytest.mark.parametrize(
    "command",
    [
        "pytest tests/x.py",
        "python -m pytest tests/x.py",
        "poetry run pytest tests/x.py",
        "uv run pytest backend/tests/x.py",
    ],
)
def test_a_plan_that_ignores_the_declaration_is_refused(command: str) -> None:
    violations = DeclaredRunnerRules().violations(
        DeclaredRunner.from_config(BACKEND), (_item(command),)
    )

    assert len(violations) == 1
    assert "'ws'" in violations[0] and command in violations[0]


@pytest.mark.parametrize(
    "command", ["uv run pytest tests/x.py -v", "ruff check .", "test -f x", "uv 'run"]
)
def test_a_plan_that_follows_it_or_runs_something_else_stands(command: str) -> None:
    runner = DeclaredRunner.from_config(BACKEND)

    assert DeclaredRunnerRules().violations(runner, (_item(command),)) == ()


def test_a_shell_test_is_not_taken_for_npm_test() -> None:
    runner = DeclaredRunner.from_config({"gates": {"test_command": "npm test"}})

    assert DeclaredRunnerRules().violations(runner, (_item("test -f x"),)) == ()


def test_the_rules_name_the_runner_the_directory_and_the_services() -> None:
    runner = DeclaredRunner.from_config(BACKEND)
    rules = DeclaredRunnerRules()

    for text in (rules.house_rule(runner), rules.plan_rule(runner)):
        for part in ("`uv run pytest`", "`backend/`", "postgres", "TEST_DATABASE_URL"):
            assert part in text, part
        assert "nothing installed" not in text
    assert "relative to" in rules.plan_rule(runner)


def test_services_alone_still_say_nothing_is_installed() -> None:
    runner = DeclaredRunner.from_config({"gates": {"services": ["redis"]}})

    text = DeclaredRunnerRules().house_rule(runner)

    assert "redis" in text and "repository root" in text and "no pip install" in text


def test_a_command_names_its_files_from_the_working_directory() -> None:
    checker = PlanReferenceChecker()
    item = _item("uv run pytest tests/x.py", hints=("backend/tests/x.py",))

    assert checker.unresolved((item,), exists=lambda path: False, directory="backend") == ()
    assert checker.unresolved((item,), exists=lambda path: False) != ()
    assert checker.unwritten(
        item.verification.commands,
        item.files_touched_hint,
        exists=lambda path: False,
        directory="backend",
    ) == ("backend/tests/x.py",)


def test_a_value_that_is_not_a_list_of_env_names_is_ignored_here() -> None:
    """The gate runner refuses it by name; this reader only quotes what it can."""
    runner = DeclaredRunner.from_config({"gates": {"env_allow": "PATH", "services": ["db"]}})

    assert runner.env_allow == ()
    assert "environment variables" not in DeclaredRunnerRules().house_rule(runner)
