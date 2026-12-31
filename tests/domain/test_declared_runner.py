# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`[gates] test_command`, `working_directory` and `services`: what a project says about how
its own tests run, and what follows from it."""

import shlex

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


MIXED = {
    "gates": {
        "test_command": "uv run pytest",
        "working_directory": "backend",
        "usage": "uv run pytest <file> -k <name>",
        "runners": [
            {
                "area": "mobile",
                "test_command": "npx jest",
                "working_directory": "mobile",
                "setup": "npm ci",
            },
            {"area": "checks", "test_command": "selah-gate", "accepts": ["pytest", "tsc"]},
        ],
    }
}


def test_several_runners_are_told_to_the_planner_with_how_each_is_used() -> None:
    runner = DeclaredRunner.from_config(MIXED)
    rule = DeclaredRunnerRules().plan_rule(runner)

    assert [each.area for each in runner.every] == ["", "mobile", "checks"]
    assert "mobile: `npx jest`, run from `mobile/`" in rule
    assert "checks: `selah-gate`, run from the repository root" in rule
    assert "uv run pytest <file> -k <name>" in rule
    assert "comes one of: pytest, tsc" in rule


@pytest.mark.parametrize(
    ("command", "directory"),
    [
        ("npx jest a.test.ts", "mobile"),
        ("uv run pytest t.py", "backend"),
        ("ruff check .", "backend"),
    ],
)
def test_a_command_runs_in_its_runners_directory(command: str, directory: str) -> None:
    runner = DeclaredRunner.from_config(MIXED)

    assert DeclaredRunnerRules().runner_for(runner, command).working_directory == directory


def test_a_command_that_cannot_be_split_is_the_default_runners() -> None:
    runner = DeclaredRunner.from_config(MIXED)

    assert DeclaredRunnerRules().runner_for(runner, "echo '") is runner


@pytest.mark.parametrize(
    "command",
    ["selah-gate sh -c 'x'", "selah-gate", "jest a.test.ts", "npx jest mobile/a.test.ts"],
)
def test_a_command_its_runner_cannot_accept_is_refused(command: str) -> None:
    runner = DeclaredRunner.from_config(MIXED)

    assert DeclaredRunnerRules().violations(runner, [_item(command)])


@pytest.mark.parametrize(
    "command", ["selah-gate pytest t.py", "npx jest a.test.ts", "ruff check ."]
)
def test_a_command_its_runner_accepts_is_not(command: str) -> None:
    runner = DeclaredRunner.from_config(MIXED)

    assert not DeclaredRunnerRules().violations(runner, [_item(command)])


def test_missing_files_are_looked_for_where_each_command_runs() -> None:
    runner = DeclaredRunner.from_config(MIXED)
    seen: list[str] = []

    PlanReferenceChecker().violations(
        [_item("npx jest < a.test.ts", "uv run pytest t.py")],
        exists=lambda path: seen.append(path) or True,
        directory=lambda c: DeclaredRunnerRules().runner_for(runner, c).working_directory,
    )

    assert {"mobile/a.test.ts", "backend/t.py"} <= set(seen)


@pytest.mark.parametrize(
    "gates",
    [
        {"runners": "npm test"},
        {"runners": [{"test_command": "npm test"}]},
        {"runners": [{"area": "web"}]},
        {"test_command": "npm test", "runners": [{"area": "web", "test_command": "npm test"}]},
        {"runners": [{"area": "web", "test_command": "npm test", "accepts": "x"}]},
        {"accepts": ["pytest"]},
        {"setup": "npm ci '"},
        {"usage": 1},
    ],
)
def test_a_runner_declaration_that_cannot_be_used_is_refused(gates: dict[str, object]) -> None:
    with pytest.raises(ValueError, match="gates"):
        DeclaredRunner.from_config({"gates": gates})


@pytest.mark.parametrize(
    "command",
    [
        "pytest tests --cov-fail-under=80",
        "pytest tests --cov-fail-under 80",
    ],
)
def test_a_coverage_floor_that_measures_nothing_is_refused(command: str) -> None:
    """Without `--cov` pytest-cov is inactive and the floor is never applied."""
    problem = DeclaredRunnerRules().problem(DeclaredRunner(), shlex.split(command))

    assert problem is not None and "--cov=" in problem


@pytest.mark.parametrize(
    "command", ["pytest --cov=app --cov-fail-under=80", "pytest --cov --cov-fail-under 80"]
)
def test_a_coverage_floor_with_something_to_measure_is_accepted(command: str) -> None:
    assert DeclaredRunnerRules().problem(DeclaredRunner(), shlex.split(command)) is None
