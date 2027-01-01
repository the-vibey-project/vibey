# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from collections.abc import Sequence
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from uuid import uuid4

import pytest

from tests.application.fakes import FakeJobRepository, make_job
from tests.fakes.queue import FakeHumanGateRepository
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.park import Park
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.build_decompose_handler import BuildDecomposeHandler
from vibey.application.engine.services.build_plan_review_handler import BuildPlanReviewHandler
from vibey.application.engine.services.gate_preflight import GatePreflight
from vibey.domain.engine.models.acceptance_criterion import AcceptanceCriterion
from vibey.domain.engine.models.declared_runner import DeclaredRunner
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.verification_spec import VerificationSpec
from vibey.domain.engine.models.work_item import WorkItem
from vibey.domain.engine.services.design_spec import DesignSpec
from vibey.domain.engine.services.job import Job
from vibey.infrastructure.engine.services.filesystem_checkout import FilesystemCheckout


def spec() -> DesignSpec:
    return DesignSpec(
        "Ship",
        (),
        (),
        (
            AcceptanceCriterion("AC-1", "given", "when", "then", "fit"),
            AcceptanceCriterion("AC-2", "given", "when", "then", "fit"),
        ),
        (),
        "one path",
    )


def _item(item_id: str, **overrides: object) -> WorkItem:
    defaults: dict[str, object] = {
        "item_id": item_id,
        "title": f"do {item_id}",
        "acceptance_ids": (),
        "depends_on": (),
        "est_effort": Effort.LOW,
        "files_touched_hint": (),
        "verification": VerificationSpec(commands=("pytest",), criteria_checked=()),
    }
    defaults.update(overrides)
    return WorkItem(**defaults)  # type: ignore[arg-type]


class Specs:
    def __init__(self, value: DesignSpec | None) -> None:
        self.value = value

    async def load(self, project_id, cycle):  # type: ignore[no-untyped-def]
        return self.value


class Decomposer:
    def __init__(self, items: tuple[WorkItem, ...]) -> None:
        self.items = items
        self.calls = 0

    async def decompose(self, spec, *, checkout=None):  # type: ignore[no-untyped-def]
        self.calls += 1
        self.checkout = checkout
        return self.items


class DyingJobRepository(FakeJobRepository):
    """The worker dies part-way through writing the fan-out. The batch is one
    transaction, so dying inside it commits nothing."""

    async def enqueue_batch(self, requests: Sequence[EnqueueRequest]) -> tuple[JobRecord, ...]:
        raise ConnectionResetError("worker died mid-batch")


def _fan_out(jobs: FakeJobRepository) -> list[JobRecord]:
    return [record for record in jobs._jobs.values() if record.kind == "build.implement"]


async def test_decompose_fans_out_build_implement_jobs_in_dependency_order() -> None:
    job = replace(make_job(uuid4()), kind="build.decompose")
    items = (
        _item("skeleton", acceptance_ids=("AC-1",)),
        _item("item-2", acceptance_ids=("AC-2",), depends_on=("skeleton",)),
    )
    jobs = FakeJobRepository()
    handler = BuildDecomposeHandler(specs=Specs(spec()), decomposer=Decomposer(items), jobs=jobs)

    outcome = await handler.handle(job)

    assert isinstance(outcome, Success)
    skeleton_job = await jobs.claim(job.project_id, owner="w", lease=timedelta(seconds=5))
    assert skeleton_job is not None
    assert skeleton_job.work_item_id == "skeleton"
    assert skeleton_job.kind == "build.implement"
    await jobs.ack(skeleton_job.id, owner="w")
    item_2_job = await jobs.claim(job.project_id, owner="w", lease=timedelta(seconds=5))
    assert item_2_job is not None
    assert item_2_job.work_item_id == "item-2"


async def test_decompose_rejects_wrong_kind_and_missing_spec() -> None:
    handler = BuildDecomposeHandler(
        specs=Specs(None), decomposer=Decomposer(()), jobs=FakeJobRepository()
    )
    assert await handler.handle(make_job(uuid4())) == Failure(
        FailureClass.VIBEY, "expected build.decompose job"
    )
    job = replace(make_job(uuid4()), kind="build.decompose")
    outcome = await handler.handle(job)
    assert outcome == Failure(FailureClass.WORK, "no accepted design spec exists")


async def test_decompose_rejects_empty_and_unmapped_decompositions() -> None:
    job = replace(make_job(uuid4()), kind="build.decompose")

    empty = BuildDecomposeHandler(
        specs=Specs(spec()), decomposer=Decomposer(()), jobs=FakeJobRepository()
    )
    assert await empty.handle(job) == Failure(
        FailureClass.WORK, "decomposition produced no work items"
    )

    unmapped_items = (_item("skeleton", acceptance_ids=("AC-1",)),)
    unmapped = BuildDecomposeHandler(
        specs=Specs(spec()), decomposer=Decomposer(unmapped_items), jobs=FakeJobRepository()
    )
    outcome = await unmapped.handle(job)
    assert isinstance(outcome, Failure)
    assert outcome.failure_class is FailureClass.WORK
    assert "AC-2" in outcome.detail


async def test_a_forward_dependency_plan_is_enqueued_whole_in_dependency_order() -> None:
    """A producer that lists a dependent before its dependency no longer fails
    half-enqueued (#265): the plan is sound, so it is put in order and fanned
    out in one batch, with every dependency edge in place."""
    job = replace(make_job(uuid4()), kind="build.decompose")
    items = (
        _item("skeleton", acceptance_ids=("AC-1",)),
        _item("item-2", acceptance_ids=("AC-2",), depends_on=("item-3",)),
        _item("item-3", acceptance_ids=(), depends_on=("skeleton",)),
    )
    jobs = FakeJobRepository()
    handler = BuildDecomposeHandler(specs=Specs(spec()), decomposer=Decomposer(items), jobs=jobs)

    outcome = await handler.handle(job)

    assert outcome == Success({"work_items": 3})
    assert jobs.calls == ["enqueue_batch"]
    by_item = {record.work_item_id: record for record in _fan_out(jobs)}
    assert list(by_item) == ["skeleton", "item-3", "item-2"]
    assert jobs.dependencies[by_item["skeleton"].id] == ()
    assert jobs.dependencies[by_item["item-3"].id] == (by_item["skeleton"].id,)
    assert jobs.dependencies[by_item["item-2"].id] == (by_item["item-3"].id,)
    for item_id, record in by_item.items():
        assert record.idempotency_key == Job.idempotency_key(
            job.project_id, job.cycle, "build.implement", item_id
        )


async def test_a_cyclic_plan_enqueues_nothing_and_names_the_cycle() -> None:
    job = replace(make_job(uuid4()), kind="build.decompose")
    items = (
        _item("skeleton", acceptance_ids=("AC-1",)),
        _item("item-2", acceptance_ids=("AC-2",), depends_on=("item-3",)),
        _item("item-3", depends_on=("item-2",)),
    )
    jobs = FakeJobRepository()
    handler = BuildDecomposeHandler(specs=Specs(spec()), decomposer=Decomposer(items), jobs=jobs)

    outcome = await handler.handle(job)

    assert isinstance(outcome, Failure)
    assert outcome.failure_class is FailureClass.WORK
    assert "dependency cycle: items 'item-2', 'item-3'" in outcome.detail
    assert _fan_out(jobs) == []
    assert "enqueue_batch" not in jobs.calls


async def test_a_bad_last_item_enqueues_nothing_of_the_good_ones_before_it() -> None:
    """The old fan-out committed every item ahead of the one it choked on;
    the whole plan is judged first now, and every violation is named."""
    job = replace(make_job(uuid4()), kind="build.decompose")
    items = (
        _item("skeleton", acceptance_ids=("AC-1",)),
        _item("item-2", acceptance_ids=("AC-2",), depends_on=("skeleton",)),
        _item("item-3", depends_on=("ghost", "phantom")),
    )
    jobs = FakeJobRepository()
    handler = BuildDecomposeHandler(specs=Specs(spec()), decomposer=Decomposer(items), jobs=jobs)

    outcome = await handler.handle(job)

    assert outcome == Failure(
        FailureClass.WORK,
        "item 'item-3' depends on unknown item 'ghost'; "
        "item 'item-3' depends on unknown item 'phantom'",
    )
    assert _fan_out(jobs) == []


async def test_a_crash_mid_batch_then_a_replay_makes_exactly_one_job_per_item() -> None:
    job = replace(make_job(uuid4()), kind="build.decompose")
    items = (
        _item("skeleton", acceptance_ids=("AC-1",)),
        _item("item-2", acceptance_ids=("AC-2",), depends_on=("skeleton",)),
        _item("item-3", depends_on=("item-2",)),
    )
    dying = DyingJobRepository()
    with pytest.raises(ConnectionResetError):
        await BuildDecomposeHandler(
            specs=Specs(spec()), decomposer=Decomposer(items), jobs=dying
        ).handle(job)
    assert _fan_out(dying) == []

    # The lease expires; the replay runs against the same, untouched queue.
    jobs = FakeJobRepository(list(dying._jobs.values()))
    outcome = await BuildDecomposeHandler(
        specs=Specs(spec()), decomposer=Decomposer(items), jobs=jobs
    ).handle(job)

    assert outcome == Success({"work_items": 3})
    assert sorted(record.work_item_id or "" for record in _fan_out(jobs)) == [
        "item-2",
        "item-3",
        "skeleton",
    ]


async def test_a_replay_after_the_fan_out_committed_never_decomposes_again() -> None:
    """The worker died between the batch's commit and the ack. The producer is
    a model: asked again it may answer with a different plan, and enqueueing
    that beside the first would orphan half of both. The replay returns the
    committed fan-out instead."""
    job = replace(make_job(uuid4()), kind="build.decompose")
    first_plan = (
        _item("skeleton", acceptance_ids=("AC-1",)),
        _item("item-2", acceptance_ids=("AC-2",), depends_on=("skeleton",)),
    )
    jobs = FakeJobRepository()
    await BuildDecomposeHandler(
        specs=Specs(spec()), decomposer=Decomposer(first_plan), jobs=jobs
    ).handle(job)

    second_plan = (_item("different", acceptance_ids=("AC-1", "AC-2")),)
    second = Decomposer(second_plan)
    outcome = await BuildDecomposeHandler(specs=Specs(spec()), decomposer=second, jobs=jobs).handle(
        job
    )

    assert outcome == Success({"work_items": 2, "replayed": True})
    assert second.calls == 0
    assert sorted(record.work_item_id or "" for record in _fan_out(jobs)) == [
        "item-2",
        "skeleton",
    ]


async def test_follow_ups_of_the_cycle_are_not_mistaken_for_its_fan_out() -> None:
    """A wind-down follow-up or verify repair is a build.implement of the same
    cycle with a key of its own; only the fan-out's own keys mean 'already
    decomposed'. A job with no work item is not one either."""
    job = replace(make_job(uuid4()), kind="build.decompose")
    jobs = FakeJobRepository()
    await jobs.enqueue(
        EnqueueRequest(
            project_id=job.project_id,
            cycle=job.cycle,
            phase=Phase.BUILD,
            kind="build.implement",
            idempotency_key=Job.idempotency_key(
                job.project_id, job.cycle, "build.implement", "skeleton:wind-down:1"
            ),
            work_item_id="skeleton",
        )
    )
    await jobs.enqueue(
        EnqueueRequest(
            project_id=job.project_id,
            cycle=job.cycle,
            phase=Phase.BUILD,
            kind="build.implement",
            idempotency_key="no-work-item",
        )
    )
    items = (_item("skeleton", acceptance_ids=("AC-1", "AC-2")),)
    decomposer = Decomposer(items)

    outcome = await BuildDecomposeHandler(
        specs=Specs(spec()), decomposer=decomposer, jobs=jobs
    ).handle(job)

    assert outcome == Success({"work_items": 1})
    assert decomposer.calls == 1


async def test_build_plan_kind_is_the_fast_loopback_spelling() -> None:
    """review.triage's fast loop-back enqueues 'build.plan'; the decompose
    handler accepts it as the same work."""
    job = replace(make_job(uuid4()), kind="build.plan")
    items = (_item("skeleton", acceptance_ids=("AC-1", "AC-2")),)
    jobs = FakeJobRepository()
    handler = BuildDecomposeHandler(specs=Specs(spec()), decomposer=Decomposer(items), jobs=jobs)

    outcome = await handler.handle(job)

    assert isinstance(outcome, Success)
    assert any(j.kind == "build.implement" for j in jobs._jobs.values())


async def test_fan_out_stamps_the_integration_base_ref_on_every_item() -> None:
    """Item branches stack on integrated code when any exists -- every
    item branching from the empty base rewrote the same module in
    parallel and guaranteed add/add merge conflicts, live."""
    from vibey.domain.engine.services.worktree_naming import WorktreeNaming

    job = replace(make_job(uuid4()), kind="build.decompose")
    items = (
        _item("skeleton", acceptance_ids=("AC-1",)),
        _item("item-2", acceptance_ids=("AC-2",), depends_on=("skeleton",)),
    )
    jobs = FakeJobRepository()
    handler = BuildDecomposeHandler(specs=Specs(spec()), decomposer=Decomposer(items), jobs=jobs)

    outcome = await handler.handle(job)

    assert isinstance(outcome, Success)
    records = list(jobs._jobs.values())
    assert len(records) == 2
    for record in records:
        # The project's own integration branch -- never a cycle-keyed name another
        # project in the same repository shares.
        assert record.payload["base_ref"] == WorktreeNaming(job.project_id, 1).integration_branch
        assert record.payload["base_ref"] == f"vibey/{job.project_id.hex[:8]}/1/integration"
        # What this item builds on, so its implement job can wait for it to be integrated.
        assert isinstance(record.payload["depends_on_items"], list)
        # What it is for and where it works, for the engine's brief.
        assert isinstance(record.payload["acceptance_ids"], list)
        assert isinstance(record.payload["files_touched_hint"], list)


class Checkout:
    def __init__(self, *present: str) -> None:
        self.present = frozenset(present)

    def exists(self, path: str) -> bool:
        return path in self.present


class Checkouts:
    def __init__(self, view: Checkout | None) -> None:
        self.view = view
        self.asked: list[object] = []

    async def checkout(self, project_id):  # type: ignore[no-untyped-def]
        self.asked.append(project_id)
        return self.view


async def test_a_plan_running_a_script_nothing_provides_is_refused_naming_it() -> None:
    """#963: the plan ran `python generate_toc.py`, which no item created and the
    checkout did not hold. Refused before anything is enqueued, the file named."""
    job = replace(make_job(uuid4()), kind="build.decompose")
    items = (
        _item(
            "ws",
            acceptance_ids=("AC-1", "AC-2"),
            verification=VerificationSpec(
                commands=("python generate_toc.py > toc.txt", "grep -c x README.md"),
                criteria_checked=("AC-1",),
            ),
        ),
    )
    jobs = FakeJobRepository()
    decomposer = Decomposer(items)
    checkouts = Checkouts(Checkout("README.md"))
    handler = BuildDecomposeHandler(
        specs=Specs(spec()), decomposer=decomposer, jobs=jobs, checkouts=checkouts
    )

    outcome = await handler.handle(job)

    assert isinstance(outcome, Failure)
    assert outcome.failure_class is FailureClass.WORK
    assert "generate_toc.py (the command 'python generate_toc.py > toc.txt' executes it)" in (
        outcome.detail
    )
    assert _fan_out(jobs) == []
    # The producer was handed the same checkout, so a model-backed one can re-ask.
    assert decomposer.checkout is checkouts.view
    assert checkouts.asked == [job.project_id]


async def test_a_plan_over_files_the_checkout_holds_fans_out() -> None:
    job = replace(make_job(uuid4()), kind="build.decompose")
    items = (
        _item(
            "ws",
            acceptance_ids=("AC-1", "AC-2"),
            verification=VerificationSpec(
                commands=("python scripts/check.py",), criteria_checked=("AC-1",)
            ),
        ),
    )
    jobs = FakeJobRepository()
    handler = BuildDecomposeHandler(
        specs=Specs(spec()),
        decomposer=Decomposer(items),
        jobs=jobs,
        checkouts=Checkouts(Checkout("scripts/check.py")),
    )

    assert await handler.handle(job) == Success({"work_items": 1})
    assert [record.work_item_id for record in _fan_out(jobs)] == ["ws"]


async def test_without_a_checkout_the_reference_rule_is_not_applied() -> None:
    """A project whose checkout is gone is judged on the structural rules alone."""
    job = replace(make_job(uuid4()), kind="build.decompose")
    items = (
        _item(
            "ws",
            acceptance_ids=("AC-1", "AC-2"),
            verification=VerificationSpec(commands=("python gone.py",), criteria_checked=()),
        ),
    )
    decomposer = Decomposer(items)
    handler = BuildDecomposeHandler(
        specs=Specs(spec()),
        decomposer=decomposer,
        jobs=FakeJobRepository(),
        checkouts=Checkouts(None),
    )

    assert await handler.handle(job) == Success({"work_items": 1})
    assert decomposer.checkout is None


async def test_each_item_carries_its_criteria_and_files_for_the_engines_brief() -> None:
    job = replace(make_job(uuid4()), kind="build.decompose")
    items = (
        _item("ws", acceptance_ids=("AC-1",), files_touched_hint=("src/a.ts", "src/b.ts")),
        _item(
            "more", acceptance_ids=("AC-2",), depends_on=("ws",), files_touched_hint=("src/c.ts",)
        ),
    )
    jobs = FakeJobRepository()
    handler = BuildDecomposeHandler(specs=Specs(spec()), decomposer=Decomposer(items), jobs=jobs)

    await handler.handle(job)

    payloads = {r.work_item_id: r.payload for r in jobs._jobs.values() if r.work_item_id}
    assert payloads["ws"]["acceptance_ids"] == ["AC-1"]
    assert payloads["ws"]["files_touched_hint"] == ["src/a.ts", "src/b.ts"]
    assert payloads["more"]["acceptance_ids"] == ["AC-2"]
    assert payloads["more"]["depends_on_items"] == ["ws"]


async def test_a_small_plan_is_sliced_into_stories_only() -> None:
    job = replace(make_job(uuid4()), kind="build.decompose")
    items = (
        _item("skeleton", acceptance_ids=("AC-1",)),
        _item("item-2", acceptance_ids=("AC-2",), depends_on=("skeleton",)),
    )
    jobs = FakeJobRepository()
    handler = BuildDecomposeHandler(specs=Specs(spec()), decomposer=Decomposer(items), jobs=jobs)

    outcome = await handler.handle(job)

    assert isinstance(outcome, Success)
    paths = {r.work_item_id: r.payload["slice_path"] for r in _fan_out(jobs)}
    assert paths == {"skeleton": ["story-skeleton"], "item-2": ["story-item-2"]}


async def test_grouping_a_large_plan_adds_no_dependency() -> None:
    """Twenty items under three named epics are grouped, and each still waits only for what
    the producer said it needs: a group is a label, not an order."""
    job = replace(make_job(uuid4()), kind="build.decompose")
    items = (
        _item("skeleton", acceptance_ids=("AC-1", "AC-2"), epic="start"),
        *(
            _item(f"item-{n:02d}", depends_on=("skeleton",), epic=f"feature-{n // 7}")
            for n in range(1, 20)
        ),
    )
    jobs = FakeJobRepository()
    handler = BuildDecomposeHandler(specs=Specs(spec()), decomposer=Decomposer(items), jobs=jobs)

    outcome = await handler.handle(job)

    assert isinstance(outcome, Success)
    payloads = {r.work_item_id: r.payload for r in _fan_out(jobs)}
    assert payloads["item-19"]["slice_titles"][0] == "feature-2"
    assert {tuple(p["depends_on_items"]) for i, p in payloads.items() if i != "skeleton"} == {
        ("skeleton",)
    }


async def test_an_unsound_slicing_enqueues_nothing() -> None:
    from vibey.domain.engine.services.slice_plan import SlicePlan

    class LosingSlicer:
        max_children = 8

        def slice(self, items):  # type: ignore[no-untyped-def]
            return SlicePlan(())

    job = replace(make_job(uuid4()), kind="build.decompose")
    items = (_item("skeleton", acceptance_ids=("AC-1", "AC-2")),)
    jobs = FakeJobRepository()
    handler = BuildDecomposeHandler(
        specs=Specs(spec()), decomposer=Decomposer(items), jobs=jobs, slicer=LosingSlicer()
    )

    outcome = await handler.handle(job)

    assert isinstance(outcome, Failure)
    assert outcome.failure_class is FailureClass.WORK
    assert "skeleton" in outcome.detail and "no story" in outcome.detail
    assert _fan_out(jobs) == []


@pytest.mark.parametrize(
    ("present", "hints", "command", "refused"),
    [
        (("backend",), (), "pytest", "without the project's runner"),
        ((), (), "uv run pytest", "gates.working_directory 'backend' is not in the checkout"),
        (("backend",), (), "uv run pytest", None),
        ((), ("backend/app.py",), "uv run pytest", None),
    ],
)
async def test_a_plan_is_held_to_the_declared_runner_and_directory(
    present: tuple[str, ...], hints: tuple[str, ...], command: str, refused: str | None
) -> None:
    item = _item(
        "ws",
        acceptance_ids=("AC-1", "AC-2"),
        files_touched_hint=hints,
        verification=VerificationSpec(commands=(command,), criteria_checked=("AC-1",)),
    )
    jobs = FakeJobRepository()
    handler = BuildDecomposeHandler(
        specs=Specs(spec()),
        decomposer=Decomposer((item,)),
        jobs=jobs,
        checkouts=Checkouts(Checkout(*present)),
        declared=DeclaredRunner(test_command="uv run pytest", working_directory="backend"),
    )

    outcome = await handler.handle(replace(make_job(uuid4()), kind="build.decompose"))

    if refused is None:
        assert isinstance(outcome, Success), outcome
    else:
        assert isinstance(outcome, Failure) and refused in outcome.detail, outcome
        assert _fan_out(jobs) == []


async def test_review_plan_holds_every_item_until_a_person_answers() -> None:
    job = replace(make_job(uuid4()), kind="build.decompose")
    items = (
        _item("skeleton", acceptance_ids=("AC-1",)),
        _item("item-2", acceptance_ids=("AC-2",), depends_on=("skeleton",)),
    )
    jobs, gates = FakeJobRepository(), FakeHumanGateRepository()
    handler = BuildDecomposeHandler(
        specs=Specs(spec()), decomposer=Decomposer(items), jobs=jobs, review_plan=True
    )
    assert isinstance(await handler.handle(job), Success)

    hold = await jobs.claim(job.project_id, owner="w", lease=timedelta(seconds=5))
    assert hold is not None and hold.kind == "build.plan_review"
    assert await jobs.claim(job.project_id, owner="x", lease=timedelta(seconds=5)) is None

    review = BuildPlanReviewHandler(jobs=jobs, gates=gates)
    parked = await review.handle(hold)
    assert isinstance(parked, Park)
    assert parked.request.kind == "plan_review"
    assert "skeleton: do skeleton\n  [1] pytest" in parked.request.prompt

    gate = await gates.raise_gate(job.project_id, hold.id, parked.request)
    assert isinstance(await review.handle(hold), Park)
    await gates.answer(gate.gate_id, answer={"choice": "build"}, answered_by="me")
    assert isinstance(await review.handle(hold), Success)


async def test_the_plan_prompt_lists_an_item_that_has_no_command_list() -> None:
    job = replace(make_job(uuid4()), kind="build.plan_review")
    other = replace(
        make_job(job.project_id),
        kind="build.implement",
        work_item_id="ws",
        payload={"title": "bare", "verification": {"commands": "pytest"}},
    )
    review = BuildPlanReviewHandler(
        jobs=FakeJobRepository([job, other]), gates=FakeHumanGateRepository()
    )

    parked = await review.handle(job)

    assert isinstance(parked, Park) and "ws: bare\n\n" in parked.request.prompt


async def test_the_plan_prompt_names_commands_whose_program_is_missing(tmp_path: Path) -> None:
    """A command that could never run was accepted, and only found once BUILD began."""
    job = replace(make_job(uuid4()), kind="build.plan_review")
    item = replace(
        make_job(job.project_id),
        kind="build.implement",
        work_item_id="docs",
        payload={"title": "docs", "verification": {"commands": ["mkdocs build", "pytest"]}},
    )
    jobs = FakeJobRepository([job, item])

    class Programs:
        def unresolved(self, programs: Sequence[str]) -> tuple[str, ...]:
            return tuple(name for name in programs if name == "mkdocs")

    review = BuildPlanReviewHandler(
        jobs=jobs,
        gates=FakeHumanGateRepository(),
        preflight=GatePreflight(programs=Programs(), jobs=jobs, checkout=tmp_path),
    )

    parked = await review.handle(job)

    assert isinstance(parked, Park)
    assert "Cannot run as planned" in parked.request.prompt
    assert (
        "work item 'docs': mkdocs build (mkdocs not found on the gate's PATH)"
        in parked.request.prompt
    )
    assert "pytest not found" not in parked.request.prompt


async def test_the_plan_prompt_says_nothing_when_every_program_is_there(tmp_path: Path) -> None:
    job = replace(make_job(uuid4()), kind="build.plan_review")
    jobs = FakeJobRepository([job])

    class Programs:
        def unresolved(self, programs: Sequence[str]) -> tuple[str, ...]:
            raise AssertionError("nothing is planned, so nothing is looked up")

    review = BuildPlanReviewHandler(
        jobs=jobs,
        gates=FakeHumanGateRepository(),
        preflight=GatePreflight(programs=Programs(), jobs=jobs, checkout=tmp_path),
    )

    parked = await review.handle(job)

    assert isinstance(parked, Park)
    assert "Cannot run as planned" not in parked.request.prompt


async def test_the_plan_prompt_says_what_each_item_waits_for_and_why() -> None:
    job = replace(make_job(uuid4()), kind="build.plan_review")
    item = replace(
        make_job(job.project_id),
        kind="build.implement",
        work_item_id="c",
        payload={
            "title": "third",
            "depends_on_items": ["a", "b"],
            "depends_why": {"b": "app/blocks.py"},
        },
    )
    review = BuildPlanReviewHandler(
        jobs=FakeJobRepository([job, item]), gates=FakeHumanGateRepository()
    )

    parked = await review.handle(job)

    assert isinstance(parked, Park)
    assert "c: third\n  after: a (planned), b (app/blocks.py)" in parked.request.prompt


@pytest.mark.parametrize(
    ("after", "summary"),
    [
        ({"a": [], "b": ["a"], "c": ["b"], "d": ["a"]}, "4 items, longest chain 3."),
        # Listed dependents first: the answer does not depend on the order jobs come back in.
        ({"c": ["b"], "b": ["a"], "a": []}, "3 items, longest chain 3."),
        ({"a": ["gone"]}, "1 item, longest chain 1."),
        ({}, "0 items, longest chain 0."),
    ],
)
async def test_the_plan_prompt_says_how_many_items_and_how_long_the_longest_chain(
    after: dict[str, list[str]], summary: str
) -> None:
    job = replace(make_job(uuid4()), kind="build.plan_review")
    items = [
        replace(
            make_job(job.project_id),
            kind="build.implement",
            work_item_id=item_id,
            payload={"title": item_id, "depends_on_items": needs},
        )
        for item_id, needs in after.items()
    ]
    review = BuildPlanReviewHandler(
        jobs=FakeJobRepository([job, *items]), gates=FakeHumanGateRepository()
    )

    parked = await review.handle(job)

    assert isinstance(parked, Park)
    assert summary in parked.request.prompt


async def test_the_plan_prompt_names_folders_the_plan_would_invent(tmp_path: Path) -> None:
    """Selah #48: screens were planned under mobile/src/app, where the router is mobile/app."""
    (tmp_path / "mobile" / "app").mkdir(parents=True)
    job = replace(make_job(uuid4()), kind="build.plan_review")
    items = [
        replace(
            make_job(job.project_id),
            kind="build.implement",
            work_item_id=name,
            payload={"title": name, "files_touched_hint": hints},
        )
        for name, hints in (
            ("one", ["mobile/src/app/meetups/index.tsx", "mobile/app/a.tsx", "README.md"]),
            ("two", ["mobile/src/app/b.tsx"]),
            ("three", "not a list"),
        )
    ]
    review = BuildPlanReviewHandler(
        jobs=FakeJobRepository([job, *items]),
        gates=FakeHumanGateRepository(),
        checkout=FilesystemCheckout(tmp_path),
    )

    parked = await review.handle(job)

    assert isinstance(parked, Park)
    assert "New folders this plan would create:\n  mobile/src/ (one)\n\n" in parked.request.prompt


class _Replanner:
    def __init__(self, *blockers: str) -> None:
        self.blockers = blockers
        self.asked: list[tuple[str, str]] = []

    async def replan(self, job: JobRecord, *, notes: str, by: str) -> tuple[str, ...]:
        self.asked.append((notes, by))
        return self.blockers


async def _answered_replan(
    replanner: _Replanner, answer: dict[str, object]
) -> tuple[Success | Park, Park]:
    job = replace(make_job(uuid4()), kind="build.plan_review")
    gates = FakeHumanGateRepository()
    review = BuildPlanReviewHandler(jobs=FakeJobRepository([job]), gates=gates, replanner=replanner)
    first = await review.handle(job)
    assert isinstance(first, Park)
    gate = await gates.raise_gate(job.project_id, job.id, first.request)
    await gates.answer(gate.gate_id, answer=answer, answered_by="adam")
    return await review.handle(job), first


async def test_a_plan_can_be_sent_back_with_notes() -> None:
    replanner = _Replanner()

    outcome, first = await _answered_replan(
        replanner, {"choice": "replan", "notes": "screens live in app/"}
    )

    assert first.request.options == ("build", "replan")
    assert "--choice replan --notes" in first.request.prompt
    assert isinstance(outcome, Success)
    assert replanner.asked == [("screens live in app/", "adam")]


async def test_a_replan_that_cannot_be_done_asks_again_and_says_why() -> None:
    replanner = _Replanner("cycle 5 is the last one")

    outcome, _ = await _answered_replan(replanner, {"choice": "replan"})

    assert isinstance(outcome, Park)
    assert outcome.request.prompt.startswith("Cannot plan again: cycle 5 is the last one")
    assert replanner.asked == [("", "adam")]
