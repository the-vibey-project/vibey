# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A direct build's decompose job makes its own items and asks no planner."""

from dataclasses import replace
from pathlib import Path
from uuid import uuid4

from tests.application.fakes import FakeJobRepository, make_job
from tests.application.test_build_decompose_handler import Decomposer, Specs
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.build_decompose_handler import BuildDecomposeHandler
from vibey.domain.engine.models.direct_build import DirectBuild
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.verification_spec import VerificationSpec
from vibey.domain.engine.models.work_item import WorkItem
from vibey.domain.engine.services.direct_build_rules import DirectBuildRules
from vibey.infrastructure.engine.services.filesystem_checkout import FilesystemCheckout

SPEC = DirectBuildRules().spec("Add a --json flag")


class Checkouts:
    def __init__(self, root: Path) -> None:
        self.root = root

    async def checkout(self, project_id):  # type: ignore[no-untyped-def]
        return FilesystemCheckout(self.root)


class Programs:
    def __init__(self, *missing: str) -> None:
        self.missing = missing

    def unresolved(self, programs):  # type: ignore[no-untyped-def]
        return tuple(p for p in programs if p in self.missing)


async def run(direct: DirectBuild, tmp_path: Path, spec=SPEC, **options):  # type: ignore[no-untyped-def]
    job = replace(
        make_job(uuid4()), kind="build.decompose", payload={"direct": direct.to_payload()}
    )
    jobs, planner = FakeJobRepository(), Decomposer(())
    handler = BuildDecomposeHandler(
        specs=Specs(spec),
        decomposer=planner,
        jobs=jobs,
        checkouts=Checkouts(tmp_path),
        programs=Programs(),
        **options,
    )
    outcome = await handler.handle(job)
    made = [r for r in jobs._jobs.values() if r.kind == "build.implement"]
    return outcome, made, planner


async def test_one_item_is_built_and_no_planner_is_asked(tmp_path: Path) -> None:
    (tmp_path / "go.mod").write_text("module x\n")
    outcome, (made,), planner = await run(DirectBuild(), tmp_path)

    assert outcome == Success({"work_items": 1})
    assert planner.calls == 0
    assert made.work_item_id == "task"
    assert made.payload["title"] == "Add a --json flag"
    assert made.payload["verification"]["commands"] == ("go test ./...",)
    assert made.payload["self_checked"] is True
    assert any("fails without your change" in note for note in made.payload["notes"])


async def test_the_persons_own_check_is_used_and_not_second_guessed(tmp_path: Path) -> None:
    _, (made,), _ = await run(DirectBuild(checks=("make check",)), tmp_path)

    assert made.payload["verification"]["commands"] == ("make check",)
    assert "self_checked" not in made.payload
    assert "notes" not in made.payload


async def test_an_empty_repository_is_told_to_write_the_check(tmp_path: Path) -> None:
    _, (made,), _ = await run(DirectBuild(), tmp_path)

    assert made.payload["verification"]["commands"] == ("bash scripts/vibey-check.sh",)
    assert made.payload["files_touched_hint"] == ["scripts/vibey-check.sh"]


async def test_a_persons_plan_is_built_in_its_own_order(tmp_path: Path) -> None:
    def item(item_id: str, *after: str) -> WorkItem:
        return WorkItem(
            item_id=item_id,
            title=f"do {item_id}",
            acceptance_ids=(),
            depends_on=after,
            est_effort=Effort.LOW,
            files_touched_hint=(),
            verification=VerificationSpec(commands=("make test",), criteria_checked=()),
        )

    spec, items = DirectBuildRules().planned("", (item("one"), item("two", "one")), ())
    outcome, made, planner = await run(
        DirectBuild(items=items, findings=("REVIEW: handle empty input",)), tmp_path, spec
    )

    assert outcome == Success({"work_items": 2})
    assert planner.calls == 0
    assert [r.work_item_id for r in made] == ["one", "two"]
    assert made[0].payload["notes"] == ["REVIEW: handle empty input"]
    assert "self_checked" not in made[0].payload


async def test_a_check_that_names_a_missing_file_is_still_refused(tmp_path: Path) -> None:
    outcome, made, _ = await run(DirectBuild(checks=("python nothing.py",)), tmp_path)

    assert isinstance(outcome, Failure)
    assert "nothing.py" in outcome.detail
    assert made == []
