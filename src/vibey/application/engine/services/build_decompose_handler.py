# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Durable ``build.decompose`` handler (M6 task 6.1).

Turns the accepted DESIGN spec into a dependency-ordered work-item graph and
fans it out as ``build.implement`` jobs. The producer's first returned
``WorkItem`` is the walking skeleton by contract -- it must have no
dependencies, matching phase-protocols.md 2.1's "goes first, alone" rule.

The plan is all-or-nothing, end to end (#265):

1. **Judged whole.** Every rule -- unique ids, known dependencies, no cycle,
   every criterion mapped, a dependency-free skeleton -- is checked over the
   whole plan before anything is enqueued, and a plan that breaks any of them
   fails naming every violation. The old fan-out resolved dependencies item by
   item and only noticed a forward dependency on reaching it, with every
   earlier item already committed.
2. **Ordered here.** A sound plan is put into dependency order by the domain
   planner, so a producer that lists a dependent before its dependency is no
   longer an error: the graph, not the list, is what the queue enforces.
3. **Enqueued in one transaction.** ``JobRepository.enqueue_batch`` commits
   every item or none, with each item's key derived from (project, cycle,
   item_id), so a crash mid-fan-out leaves nothing to orphan and a replay
   neither duplicates nor orphans.
4. **Only files something provides.** Given a checkout, a plan whose verification
   executes or reads a file that is neither in the checkout nor created by the item
   or an item it depends on is refused, naming every such file (#963's plan ran
   `python generate_toc.py`, a script nothing created, and BUILD burned four attempts
   looking for it). The producer is handed the checkout so it can re-ask its model;
   the handler judges the result again, whichever producer answered.
5. **Sliced whole, then run in order.** Before anything is enqueued the plan is laid over
   the four CDD layers -- project, phase, epic, story (ADR-0092, #1666) -- as many as its size
   needs, and each group's first stories are made to wait for the last stories of the group
   before it. The slicing is judged like the rest of the plan, and it exists whole before the
   one transaction that enqueues it, so no item starts until all of it is sliced.
6. **Never decomposed twice.** A replay that finds its own fan-out already
   committed (the worker died between the commit and the ack) returns it
   instead of asking the producer again: the producers are models, and a
   second answer would enqueue a second plan beside the first.

A job carrying a `direct` request (`vibey new --build`) asks no producer: the items are the
person's own plan, or the whole task as one item with a check chosen here (ADR-0145). Every
rule above still judges them.
"""

from collections.abc import Mapping, Sequence
from dataclasses import asdict, replace

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.build_plan_review_handler import BuildPlanReviewHandler
from vibey.application.engine.services.interfaces.build_decompose_handler_interface import (
    BuildDecomposeHandlerInterface,
)
from vibey.application.engine.services.interfaces.checkout_locator_interface import (
    CheckoutLocatorInterface,
)
from vibey.application.engine.services.interfaces.checkout_view_interface import (
    CheckoutViewInterface,
)
from vibey.application.engine.services.interfaces.design_spec_reader_interface import (
    DesignSpecReaderInterface,
)
from vibey.application.engine.services.interfaces.gate_programs_interface import (
    GateProgramsInterface,
)
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.work_plan_producer_interface import (
    WorkPlanProducerInterface,
)
from vibey.domain.engine.models.declared_runner import DeclaredRunner
from vibey.domain.engine.models.direct_build import DirectBuild
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.work_item import WorkItem
from vibey.domain.engine.services.check_chooser import CheckChooser
from vibey.domain.engine.services.declared_runner_rules import DeclaredRunnerRules
from vibey.domain.engine.services.design_spec import DesignSpec
from vibey.domain.engine.services.direct_build_rules import DirectBuildRules
from vibey.domain.engine.services.engine_plan import EnginePlan
from vibey.domain.engine.services.interfaces.auto_slicer_interface import AutoSlicerInterface
from vibey.domain.engine.services.interfaces.check_chooser_interface import CheckChooserInterface
from vibey.domain.engine.services.interfaces.decomposition_planner_interface import (
    DecompositionPlannerInterface,
)
from vibey.domain.engine.services.interfaces.direct_build_rules_interface import (
    DirectBuildRulesInterface,
)
from vibey.domain.engine.services.interfaces.plan_reference_checker_interface import (
    PlanReferenceCheckerInterface,
)
from vibey.domain.engine.services.job import Job
from vibey.domain.engine.services.plan_references import PlanReferences
from vibey.domain.engine.services.slice_plan import SlicePlan
from vibey.domain.engine.services.slicing import Slicing
from vibey.domain.engine.services.worktree_naming import WorktreeNaming


class BuildDecomposeHandler(BuildDecomposeHandlerInterface):
    _ITEM_KIND = "build.implement"

    def __init__(
        self,
        *,
        specs: DesignSpecReaderInterface,
        decomposer: WorkPlanProducerInterface,
        jobs: JobRepositoryInterface,
        planner: DecompositionPlannerInterface = EnginePlan.decomposition_planner(),
        checkouts: CheckoutLocatorInterface | None = None,
        references: PlanReferenceCheckerInterface = PlanReferences.plan_reference_checker(),
        slicer: AutoSlicerInterface = Slicing.auto_slicer(),
        declared: DeclaredRunner = DeclaredRunner(),
        review_plan: bool = False,
        programs: GateProgramsInterface | None = None,
        chooser: CheckChooserInterface = CheckChooser(),
        direct_rules: DirectBuildRulesInterface = DirectBuildRules(),
    ) -> None:
        # None: no way to look a program up, so a detected check is taken as installed.
        self._programs = programs
        self._chooser = chooser
        self._direct_rules = direct_rules
        self._review_plan = review_plan
        self._declared = declared
        self._rules = DeclaredRunnerRules()
        self._specs = specs
        self._decomposer = decomposer
        self._jobs = jobs
        self._planner = planner
        # None: no checkout to judge references against (a deployment without one, and
        # the unit tests of the rules above); the reference rule is then not applied.
        self._checkouts = checkouts
        self._references = references
        self._slicer = slicer

    def _missing_directory(
        self, checkout: CheckoutViewInterface, items: Sequence[WorkItem]
    ) -> tuple[str, ...]:
        """A declared working directory that neither exists nor is planned would fail every
        gate: most likely a typo in `[gates]`."""
        hints = tuple(hint for item in items for hint in item.files_touched_hint)
        return tuple(
            f"gates.working_directory {directory!r} is not in the checkout and no item creates it"
            for runner in self._declared.every
            if (directory := runner.working_directory)
            and not checkout.exists(directory)
            and not any(hint.startswith(f"{directory}/") for hint in hints)
        )

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        # "build.plan" is the review fast loop-back's spelling of the same
        # work (review_triage_handler.py enqueues it at cycle+1); both kinds
        # decompose the cycle's accepted spec.
        if job.kind not in ("build.decompose", "build.plan"):
            return Failure(FailureClass.VIBEY, "expected build.decompose job")

        fanned_out = await self._fanned_out(job)
        if fanned_out:
            return Success({"work_items": len(fanned_out), "replayed": True})

        spec = await self._specs.load(job.project_id, job.cycle)
        if spec is None:
            return Failure(FailureClass.WORK, "no accepted design spec exists")

        checkout = (
            await self._checkouts.checkout(job.project_id) if self._checkouts is not None else None
        )
        notes: tuple[str, ...] = ()
        self_checked = False
        direct = job.payload.get(DirectBuild.PAYLOAD_KEY)
        if isinstance(direct, Mapping):
            items, notes, self_checked = self._direct_items(
                spec, DirectBuild.from_payload(direct), checkout
            )
        else:
            items = await self._decomposer.decompose(spec, checkout=checkout)
        if not items:
            return Failure(FailureClass.WORK, "decomposition produced no work items")

        criteria_ids = tuple(criterion.criterion_id for criterion in spec.criteria)
        violations = self._planner.violations(
            items, criteria_ids=criteria_ids, walking_skeleton_item_id=items[0].item_id
        )
        if checkout is not None:
            violations += self._references.violations(
                items,
                exists=checkout.exists,
                directory=lambda c: self._rules.runner_for(self._declared, c).working_directory,
            )
        violations += self._rules.violations(self._declared, items)
        if checkout is not None:
            violations += self._missing_directory(checkout, items)
        if violations:
            return Failure(FailureClass.WORK, "; ".join(violations))

        ordered = self._planner.serialized(
            self._planner.in_dependency_order(items),
            walking_skeleton_item_id=items[0].item_id,
        )
        slices = self._slicer.slice(ordered)
        slice_violations = slices.violations(tuple(item.item_id for item in ordered))
        if slice_violations:
            return Failure(FailureClass.WORK, "; ".join(slice_violations))

        sequenced = self._slicer.sequence(ordered, slices)
        await self._jobs.enqueue_batch(
            self._batch(job, sequenced, slices, notes=notes, self_checked=self_checked)
        )
        return Success({"work_items": len(sequenced)})

    def _direct_items(
        self,
        spec: DesignSpec,
        direct: DirectBuild,
        checkout: CheckoutViewInterface | None,
    ) -> tuple[tuple[WorkItem, ...], tuple[str, ...], bool]:
        """The items of a direct build, what each is told besides the task, and whether vibey
        (not the person) chose the check they are proved by."""
        if direct.items:
            return direct.items, direct.findings, False
        programs = self._programs
        choice = self._chooser.choose(
            explicit=direct.checks,
            declared=self._declared,
            exists=checkout.exists if checkout is not None else lambda _path: False,
            read=checkout.read_text if checkout is not None else lambda _path: None,
            missing=programs.unresolved if programs is not None else lambda _names: (),
        )
        return (
            self._direct_rules.items(spec.objective, spec.criteria, choice),
            (*choice.notes, *direct.findings),
            choice.source != "flag",
        )

    async def _fanned_out(self, job: JobRecord) -> tuple[JobRecord, ...]:
        """This cycle's fan-out, if an earlier attempt already committed it.

        Only the fan-out's own rows count: a wind-down follow-up or a verify
        repair is a ``build.implement`` of the same cycle too, but its key is
        derived from a different subject, so it never matches its item's key.
        The batch is atomic, so finding any of the fan-out means finding all
        of it.
        """
        existing = await self._jobs.list_for_cycle(
            job.project_id, cycle=job.cycle, kind=self._ITEM_KIND
        )
        return tuple(
            record
            for record in existing
            if record.work_item_id is not None
            and record.idempotency_key == self._item_key(job, record.work_item_id)
        )

    def _batch(
        self,
        job: JobRecord,
        items: Sequence[WorkItem],
        slices: SlicePlan,
        *,
        notes: Sequence[str] = (),
        self_checked: bool = False,
    ) -> tuple[EnqueueRequest, ...]:
        extra: dict[str, object] = {}
        if notes:
            extra["notes"] = list(notes)
        if self_checked:
            extra["self_checked"] = True
        requests = tuple(self._request(job, item, slices, extra) for item in items)
        if not self._review_plan:
            return requests
        hold = EnqueueRequest(
            project_id=job.project_id,
            cycle=job.cycle,
            phase=Phase.BUILD,
            kind=BuildPlanReviewHandler.KIND,
            idempotency_key=Job.idempotency_key(
                job.project_id, job.cycle, BuildPlanReviewHandler.KIND, "hold"
            ),
            payload={},
        )
        return (
            hold,
            *(
                replace(r, depends_on_keys=(*r.depends_on_keys, hold.idempotency_key))
                for r in requests
            ),
        )

    def _request(
        self,
        job: JobRecord,
        item: WorkItem,
        slices: SlicePlan,
        extra: Mapping[str, object],
    ) -> EnqueueRequest:
        return EnqueueRequest(
            project_id=job.project_id,
            cycle=job.cycle,
            phase=Phase.BUILD,
            kind=self._ITEM_KIND,
            idempotency_key=self._item_key(job, item.item_id),
            work_item_id=item.item_id,
            payload={
                "title": item.title,
                "verification": asdict(item.verification),
                # The items this one builds on. The queue only waits for their implement
                # jobs; the implement handler also waits until each is integrated, so this
                # item's branch really does stack on their code.
                "depends_on_items": list(item.depends_on),
                "depends_why": dict(item.depends_why),
                # What this item is for and where it works: the engine's prompt is built from
                # these and the accepted spec (`application/build_brief.py`).
                "acceptance_ids": list(item.acceptance_ids),
                "files_touched_hint": list(item.files_touched_hint),
                # Where the item sits in the sliced plan, outermost slice first, ending in its
                # own story: the project, phase and epic it belongs to (ADR-0092).
                "slice_path": list(slices.path_of(item.item_id)),
                "slice_titles": list(slices.titles_of(item.item_id)),
                # Item branches stack on already-integrated code when
                # any exists (the worktree manager falls back to HEAD
                # before the first integrate): every item branching
                # from the empty base rewrote the same module in
                # parallel and guaranteed add/add merge conflicts.
                # The project's own integration branch: names carry the project, so
                # no other delivery in the same repository shares it.
                "base_ref": WorktreeNaming(job.project_id, job.cycle).integration_branch,
                **extra,
            },
            requirement={"effort": item.est_effort.name.lower()},
            # By key, not job id: the dependencies are earlier requests of
            # the same batch, whose ids do not exist until it commits.
            depends_on_keys=tuple(self._item_key(job, dep) for dep in item.depends_on),
        )

    def _item_key(self, job: JobRecord, item_id: str) -> str:
        return Job.idempotency_key(job.project_id, job.cycle, self._ITEM_KIND, item_id)
