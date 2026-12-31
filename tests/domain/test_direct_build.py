# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A direct build: the task becomes a spec and work items without a planner."""

from collections.abc import Sequence

import pytest

from vibey.domain.engine.models.declared_runner import DeclaredRunner
from vibey.domain.engine.models.direct_build import DirectBuild
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.verification_spec import VerificationSpec
from vibey.domain.engine.models.work_item import WorkItem
from vibey.domain.engine.services.check_chooser import CheckChooser
from vibey.domain.engine.services.direct_build_rules import DirectBuildRules

PLANNED = WorkItem(
    item_id="one",
    title="do one",
    acceptance_ids=(),
    depends_on=(),
    est_effort=Effort.LOW,
    files_touched_hint=("a.py",),
    verification=VerificationSpec(commands=("pytest",), criteria_checked=()),
    epic="core",
)


def choose(
    files: dict[str, str] | None = None,
    *,
    explicit: Sequence[str] = (),
    declared: DeclaredRunner | None = None,
    absent: Sequence[str] = (),
):
    held = files or {}
    return CheckChooser().choose(
        explicit=tuple(explicit),
        declared=declared or DeclaredRunner(),
        exists=lambda path: path in held,
        read=held.get,
        missing=lambda programs: tuple(p for p in programs if p in absent),
    )


def test_the_request_survives_a_job_payload() -> None:
    direct = DirectBuild(checks=("pytest -q",), items=(PLANNED,), findings=("fix it",))
    assert DirectBuild.from_payload(direct.to_payload()) == direct


def test_an_empty_payload_is_a_bare_request() -> None:
    assert DirectBuild.from_payload({}) == DirectBuild()


def test_the_task_becomes_a_buildable_spec() -> None:
    spec = DirectBuildRules().spec("  Add a --json flag\n\nto status  ")
    assert spec.objective == "Add a --json flag\n\nto status"
    assert spec.is_buildable() == ()
    assert [c.criterion_id for c in spec.criteria] == ["AC-1"]


@pytest.mark.parametrize("raw", ["", "  \n ", "x" * 12_001])
def test_a_task_that_cannot_be_briefed_is_refused(raw: str) -> None:
    with pytest.raises(ValueError):
        DirectBuildRules().spec(raw)


def test_one_item_carries_the_whole_task_and_its_check() -> None:
    rules = DirectBuildRules()
    spec = rules.spec("Add a --json flag to status\nwith tests")
    (item,) = rules.items(spec.objective, spec.criteria, choose(explicit=["pytest tests/cli"]))
    assert item.item_id == "task"
    assert item.title == "Add a --json flag to status"
    assert item.acceptance_ids == ("AC-1",)
    assert item.verification.criteria_checked == ("AC-1",)
    assert item.verification.commands == ("pytest tests/cli",)


def test_a_long_first_line_is_cut_for_the_title() -> None:
    assert len(DirectBuildRules().title("word " * 60)) <= 72


def test_a_plan_without_criteria_gets_one_per_item() -> None:
    rules = DirectBuildRules()
    spec, items = rules.planned("", (PLANNED,), ())
    assert [c.criterion_id for c in spec.criteria] == ["AC-1"]
    assert items[0].acceptance_ids == ("AC-1",)
    assert items[0].verification.criteria_checked == ("AC-1",)
    assert spec.objective == "do one"


def test_a_plan_with_criteria_keeps_them() -> None:
    rules = DirectBuildRules()
    given = rules.spec("x").criteria
    spec, items = rules.planned("the goal", (PLANNED,), given)
    assert spec.criteria == given
    assert spec.objective == "the goal"
    assert items == (PLANNED,)


def test_an_explicit_check_wins_and_asks_for_nothing_more() -> None:
    choice = choose({"package.json": "{}"}, explicit=["make check"])
    assert (choice.commands, choice.source, choice.notes) == (("make check",), "flag", ())


def test_the_declared_test_commands_come_next() -> None:
    declared = DeclaredRunner(
        test_command="uv run pytest",
        others=(DeclaredRunner(test_command="npm run", accepts=("test",), area="web"),),
    )
    choice = choose(declared=declared)
    assert choice.commands == ("uv run pytest", "npm run test")
    assert choice.source == "gates"
    assert choice.notes


@pytest.mark.parametrize(
    ("files", "command"),
    [
        ({"scripts/vibey-check.sh": ""}, "bash scripts/vibey-check.sh"),
        ({"pytest.ini": ""}, "pytest"),
        ({"tests/conftest.py": ""}, "pytest"),
        ({"pyproject.toml": "[tool.pytest.ini_options]"}, "pytest"),
        ({"uv.lock": "", "pytest.ini": ""}, "uv run pytest"),
        ({"package.json": '{"scripts": {"test": "vitest"}}'}, "npm test"),
        ({"Cargo.toml": ""}, "cargo test"),
        ({"go.mod": ""}, "go test ./..."),
        ({"Makefile": "build:\n\ttrue\ntest:\n\ttrue\n"}, "make test"),
    ],
)
def test_the_repository_names_its_own_check(files: dict[str, str], command: str) -> None:
    choice = choose(files)
    assert (choice.commands, choice.source) == ((command,), "detected")


@pytest.mark.parametrize(
    "files",
    [
        {},
        {"package.json": "not json"},
        {"package.json": "[]"},
        {"package.json": '{"scripts": []}'},
        {"package.json": '{"scripts": {"test": "echo \\"Error: no test specified\\""}}'},
        {"Makefile": "build:\n\ttrue\n"},
        {"pyproject.toml": "[project]"},
    ],
)
def test_with_nothing_to_run_the_work_must_write_the_check(files: dict[str, str]) -> None:
    choice = choose(files)
    assert choice.commands == ("bash scripts/vibey-check.sh",)
    assert choice.source == "written"
    assert choice.files == ("scripts/vibey-check.sh",)
    assert any("scripts/vibey-check.sh" in note for note in choice.notes)


def test_a_check_whose_program_is_missing_is_passed_over() -> None:
    choice = choose({"Cargo.toml": "", "go.mod": ""}, absent=["cargo"])
    assert choice.commands == ("go test ./...",)


def test_a_declared_working_directory_is_where_the_check_is_looked_for() -> None:
    declared = DeclaredRunner(working_directory="api")
    assert choose({"api/go.mod": ""}, declared=declared).commands == ("go test ./...",)
    assert choose(declared=declared).files == ("api/scripts/vibey-check.sh",)


def test_an_item_that_is_not_an_object_is_refused() -> None:
    with pytest.raises(ValueError, match="not an object"):
        DirectBuild.from_payload({"items": ["a title"]})
