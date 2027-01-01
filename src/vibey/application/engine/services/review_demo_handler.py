# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Durable ``review.demo`` handler (M7 tasks 7.1 & 7.3).

Produces the review demo artifacts under ``.vibey/runs/<cycle>/review/``:
- ``DEMO.md``: what was built, per acceptance criterion, with evidence
- ``run-it.sh``: exact commands to see it working locally (executable)
- ``walkthrough.md``: narrated tour of significant diffs by intent
- ``evidence/test-report.xml`` & ``evidence/coverage.json``: what the integration gates
  actually did, read from the ledger (``domain/integration_evidence.py``). Never a
  default: an unmeasured cycle is reported as unmeasured, and coverage is never claimed.
- ``deltas.md``: what changed vs the spec, and why, generated directly from
  projections so assumptions and findings cannot be silently omitted.

Task 7.3: Runs automated reviews (code review, security review) and raises pre-triaged
findings on the ledger before the human developer sees them.

On success, records an ARTIFACT_PRODUCED ledger event and enqueues ``review.collect``.
"""

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.automated_finding import AutomatedFinding
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.gate_command_unstartable import GateCommandUnstartable
from vibey.application.engine.models.park import Park
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.interfaces.automated_review_runner_interface import (
    AutomatedReviewRunnerInterface,
)
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.design_spec_reader_interface import (
    DesignSpecReaderInterface,
)
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.phase_ledger_interface import PhaseLedgerInterface
from vibey.application.engine.services.interfaces.review_artifact_writer_interface import (
    ReviewArtifactWriterInterface,
)
from vibey.application.engine.services.interfaces.review_demo_handler_interface import (
    ReviewDemoHandlerInterface,
)
from vibey.application.engine.services.unstartable_gate import UnstartableGate
from vibey.domain.engine.models.declared_runner import DeclaredRunner
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.integration_evidence import IntegrationEvidence
from vibey.domain.engine.services.job import Job
from vibey.domain.engine.services.projections import Projections
from vibey.domain.engine.services.review import Review
from vibey.domain.engine.services.worktree import Worktree
from vibey.domain.engine.services.worktree_naming import WorktreeNaming


class ReviewDemoHandler(ReviewDemoHandlerInterface):
    def __init__(
        self,
        *,
        specs: DesignSpecReaderInterface,
        ledger: PhaseLedgerInterface,
        artifacts: ReviewArtifactWriterInterface,
        jobs: JobRepositoryInterface,
        clock: ClockInterface,
        automated_reviewer: AutomatedReviewRunnerInterface | None = None,
        declared: DeclaredRunner | None = None,
    ) -> None:
        self._specs = specs
        self._ledger = ledger
        self._artifacts = artifacts
        self._jobs = jobs
        self._clock = clock
        self._automated_reviewer = automated_reviewer
        self._declared = declared or DeclaredRunner()

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        if job.kind != "review.demo":
            return Failure(FailureClass.VIBEY, "expected review.demo job")

        spec = await self._specs.load(job.project_id, job.cycle)
        if spec is None:
            return Failure(FailureClass.WORK, "no accepted design spec exists")

        # An unmeasured cycle -- no record, or an item whose plan ran no command --
        # still reaches the reviewer, but every artifact says it is unmeasured: never a
        # default pass (sub-doctrine 10.f). REVIEW already waits for a person's verdict,
        # so the gap is in front of a human either way.
        evidence = IntegrationEvidence.from_ledger(
            await self._ledger.all_for_project(job.project_id), cycle=job.cycle
        )

        suite = ""
        if self._automated_reviewer is not None:
            try:
                scan = await self._record_automated_scan(job, self._automated_reviewer)
                if command := self._declared.review_command:
                    failed = any(f.text.startswith(Review.WHOLE_SUITE_FAILED) for f in scan)
                    verdict = "failed" if failed else "passed"
                    suite = f"\n\n`{command}` on the integration branch {verdict}."
            except GateCommandUnstartable as unstartable:
                # Not a finding about the code, and not a check that passed: it never ran.
                return Park(UnstartableGate().request(unstartable.commands))

        events = await self._ledger.all_for_project(job.project_id)
        deltas = Projections.build_deltas(events)

        run_commands_raw = job.payload.get("run_commands", ())
        run_commands = (
            tuple(str(c) for c in run_commands_raw)
            if isinstance(run_commands_raw, list | tuple)
            else ()
        )
        # What the person can run: what the job names, else the declared runners, else
        # the commands the integration gates really ran.
        run_commands = (
            run_commands
            or Review.runner_commands(self._declared)
            or tuple(dict.fromkeys(run.command for item in evidence.items for run in item.runs))
        )
        items = await self._jobs.list_for_cycle(
            job.project_id, cycle=job.cycle, kind="build.implement"
        )
        covers: dict[str, tuple[str, ...]] = {}
        for item in items:
            criteria = item.payload.get("acceptance_ids")
            if item.work_item_id is not None and isinstance(criteria, list | tuple):
                covers[item.work_item_id] = tuple(str(c) for c in criteria)
        # Code that was there before the project has no built tree: it runs in the checkout.
        tree = (
            ""
            if job.payload.get("existing_code")
            else WorktreeNaming(job.project_id, job.cycle).worktree_subpath(
                Worktree.INTEGRATION_ITEM_ID
            )
        )
        summary = str(job.payload.get("summary", ""))

        artifacts_dict: dict[str, str] = {
            "DEMO.md": Review.render_demo_markdown(
                spec,
                evidence=Review.criterion_evidence(covers, evidence),
                gate_summary=evidence.statement() + suite,
            ),
            "run-it.sh": Review.render_run_it_script(run_commands, tree=tree),
            "walkthrough.md": Review.render_walkthrough_markdown(spec=spec, summary=summary),
            "deltas.md": Review.render_deltas_markdown(deltas),
            "evidence/test-report.xml": evidence.junit_xml(),
            "evidence/coverage.json": evidence.coverage_json(),
        }

        written = await self._artifacts.write_review_artifacts(
            job.project_id,
            job.cycle,
            artifacts_dict,
            executable=["run-it.sh"],
        )

        await self._ledger.append_event(
            project_id=job.project_id,
            cycle=job.cycle,
            job_id=job.id,
            kind=EventKind.ARTIFACT_PRODUCED,
            payload={
                "artifact_id": f"review-demo-c{job.cycle}",
                "cycle": job.cycle,
                "artifacts": [str(p) for p in written.values()],
            },
        )

        await self._jobs.enqueue(
            EnqueueRequest(
                project_id=job.project_id,
                cycle=job.cycle,
                phase=Phase.REVIEW,
                kind="review.collect",
                idempotency_key=Job.idempotency_key(
                    job.project_id, job.cycle, "review.collect", "interactive"
                ),
                requirement={"effort": Effort.HIGH.name.lower()},
            )
        )

        return Success(
            {
                "cycle": job.cycle,
                "artifacts": tuple(artifacts_dict.keys()),
                "evidence_measured": evidence.measured,
            }
        )

    async def _record_automated_scan(
        self, job: JobRecord, reviewer: AutomatedReviewRunnerInterface
    ) -> tuple[AutomatedFinding, ...]:
        """A fresh scan is the whole truth about automated findings. What it no longer
        finds is superseded -- a stale worktree's dead-code finding looped an accepted
        review back into BUILD live. What it finds again stays open under its own id, so a
        redelivery adds nothing (#1889). User-raised findings are never touched."""
        scan = await reviewer.run_automated_reviews(job.project_id, job.cycle)
        raised: list[str] = []
        resolved: set[str] = set()
        for event in await self._ledger.all_for_project(job.project_id):
            if not event.interpretable:
                continue
            finding_id = str(event.payload.get("finding_id", ""))
            if not finding_id:
                continue
            if event.kind is EventKind.FINDING_RAISED and event.payload.get("automated") is True:
                raised.append(finding_id)
            elif event.kind is EventKind.FINDING_RESOLVED:
                resolved.add(finding_id)

        found = {
            Review.automated_finding_id(
                category=finding.category,
                text=finding.text,
                severity=finding.severity,
                ambiguity=finding.ambiguity,
                resolved=resolved,
                supplied=finding.finding_id,
            ): finding
            for finding in scan
        }
        still_open = [finding_id for finding_id in raised if finding_id not in resolved]
        for finding_id in still_open:
            if finding_id in found:
                continue
            await self._ledger.append_event(
                project_id=job.project_id,
                cycle=job.cycle,
                job_id=job.id,
                kind=EventKind.FINDING_RESOLVED,
                payload={
                    "finding_id": finding_id,
                    "resolution": (
                        f"superseded by the fresh automated review scan of cycle {job.cycle}"
                    ),
                },
            )
        for finding_id, finding in found.items():
            if finding_id in still_open:
                continue
            await self._ledger.append_event(
                project_id=job.project_id,
                cycle=job.cycle,
                job_id=job.id,
                kind=EventKind.FINDING_RAISED,
                payload={
                    "finding_id": finding_id,
                    "text": finding.text,
                    "severity": finding.severity.value,
                    "ambiguity": finding.ambiguity.value,
                    "category": finding.category,
                    "automated": True,
                },
            )
        return scan
