# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Durable ``review.publish`` handler: the last step of a delivered project.

After REVIEW is accepted and the deployment choice is ``local_only``, a project whose
``[publish] mode`` is not ``off`` does not finish yet: this job gets its work off the machine
first. A checkout with a remote has its branch pushed and a pull request opened; one with no
remote gets a new GitHub repository. Then, and only then, the project is DONE.

Both leave the machine and neither is easily taken back, so:

- ``off`` (the default) never reaches here, and a job that does anyway finishes without doing
  anything.
- ``interview`` raises a ``publish_interview`` gate whose prompt says exactly what would be
  pushed and where, and waits. The gate has no default and never times out to one. An answer
  that cannot be used (a field that is not one, an option posing as a name) is not guessed at:
  a new gate says what to fix.
- ``auto`` publishes the proposal without a gate; a worker started with ``--auto-publish``
  does the same for ``interview`` by answering it ``accept_defaults``.
- A publisher that is not ready (``gh`` missing, not logged in) parks the job on an
  ``engine_misconfigured`` gate: fix it, answer anything, and it retries.

Nothing is forced, the project's default branch is never pushed to, and a retry after a
partial failure finishes the work instead of repeating it.
"""

from __future__ import annotations

from pathlib import Path

from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.park import Park
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.interfaces.design_spec_reader_interface import (
    DesignSpecReaderInterface,
)
from vibey.application.engine.services.interfaces.human_gate_repository_interface import (
    HumanGateRepositoryInterface,
)
from vibey.application.engine.services.interfaces.phase_ledger_interface import PhaseLedgerInterface
from vibey.application.engine.services.interfaces.project_store_interface import (
    ProjectStoreInterface,
)
from vibey.application.engine.services.interfaces.publisher_interface import PublisherInterface
from vibey.application.engine.services.interfaces.review_publish_handler_interface import (
    ReviewPublishHandlerInterface,
)
from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.publish_answer_error import PublishAnswerError
from vibey.domain.engine.models.publish_decision import PublishDecision
from vibey.domain.engine.models.publish_failed import PublishFailed
from vibey.domain.engine.services.publish import Publish
from vibey.domain.engine.services.publish_config import PublishConfig
from vibey.domain.engine.services.publish_plan import PublishPlan
from vibey.domain.engine.services.worktree_naming import WorktreeNaming


class ReviewPublishHandler(ReviewPublishHandlerInterface):
    """Declared by the worker's `JobHandler` seam; registered for ``review.publish``."""

    PUBLISH_INTERVIEW_GATE_KIND = "publish_interview"

    """Its answers: `{"choice": "accept_defaults" | "custom" | "skip", ...fields}`."""

    def __init__(
        self,
        *,
        ledger: PhaseLedgerInterface,
        gates: HumanGateRepositoryInterface,
        projects: ProjectStoreInterface,
        specs: DesignSpecReaderInterface,
        publisher: PublisherInterface,
    ) -> None:
        self._ledger = ledger
        self._gates = gates
        self._projects = projects
        self._specs = specs
        self._publisher = publisher

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        if job.kind != "review.publish":
            return Failure(FailureClass.VIBEY, "expected review.publish job")
        project = await self._projects.get(job.project_id)
        if project is None:
            return Failure(FailureClass.VIBEY, f"unknown project {job.project_id}")
        try:
            config = PublishConfig.from_data(project.config)
        except ConfigError as exc:
            return Failure(FailureClass.VIBEY, f"the [publish] settings are not valid: {exc}")
        if config.mode == "off":
            return await self._finish_without_publishing(job, "publishing is off")

        problem = await self._publisher.problem()
        if problem is not None:
            return Park(
                HumanGateRequest(
                    kind="engine_misconfigured",
                    prompt=(
                        f"Publishing project {project.name!r} cannot be done yet: {problem}. "
                        "Fix that, then answer anything to retry."
                    ),
                )
            )

        repo_path = Path(project.repo_path)
        try:
            target = await self._publisher.inspect(
                repo_path,
                branch=WorktreeNaming(job.project_id, job.cycle).integration_branch,
                remote=config.remote,
            )
        except PublishFailed as exc:
            return Failure(FailureClass.VIBEY, str(exc))
        spec = await self._specs.load(job.project_id, job.cycle)
        plan = Publish.default_plan(
            project_name=project.name,
            objective=spec.objective if spec is not None else "",
            criteria=tuple(c.criterion_id for c in spec.criteria) if spec is not None else (),
            cycle=job.cycle,
            target=target,
            config=config,
        )

        if config.mode == "auto":
            return await self._publish(job, plan, repo_path)
        return await self._interview(job, plan, repo_path)

    async def _interview(self, job: JobRecord, plan: PublishPlan, repo_path: Path) -> Queue.Outcome:
        gate = await self._gates.latest_for_job(job.id)
        if gate is None:
            request = self._request(plan)
            raised = await self._gates.raise_gate(job.project_id, job.id, request)
            return Park(request, gate=raised)
        if gate.answer is None:
            return Park(
                HumanGateRequest(
                    kind=gate.kind,
                    prompt=gate.prompt,
                    options=gate.options,
                    default_answer=gate.default_answer,
                )
            )
        try:
            decision = Publish.decide(plan, gate.answer)
        except PublishAnswerError as exc:
            # The last gate is answered, so the worker raises a fresh one for this request.
            return Park(self._request(plan, complaint=str(exc)))
        if decision.plan is None:
            return await self._skip(job, decision)
        return await self._publish(job, decision.plan, repo_path)

    @staticmethod
    def _request(plan: PublishPlan, *, complaint: str | None = None) -> HumanGateRequest:
        lead = f"Your answer could not be used: {complaint}.\n\n" if complaint else ""
        return HumanGateRequest(
            kind=ReviewPublishHandler.PUBLISH_INTERVIEW_GATE_KIND,
            prompt=(
                f"{lead}The project is finished and reviewed. Publish it?\n\n"
                f"{plan.summary()}\n\n"
                "accept_defaults publishes exactly that; skip finishes the project locally; "
                "custom changes the fields you name (title, body, base, draft, visibility, "
                "repo, owner, description), e.g. --raw "
                '\'{"choice": "custom", "draft": false}\'.'
            ),
            options=Publish.CHOICES,
            # Nothing is published by silence: the declared default is the safe one.
            default_answer="skip",
        )

    async def _publish(self, job: JobRecord, plan: PublishPlan, repo_path: Path) -> Queue.Outcome:
        try:
            result = await self._publisher.publish(plan, repo_path=repo_path)
        except PublishFailed as exc:
            return Failure(FailureClass.VIBEY, f"publishing failed: {exc}")
        await self._ledger.append_event(
            job.project_id,
            job.cycle,
            job.id,
            EventKind.PUBLISH_COMPLETED,
            {
                "kind": result.kind.value,
                "url": result.url,
                "branch": plan.branch,
                "draft": plan.draft,
                "visibility": plan.visibility,
            },
        )
        await self._projects.transition(job.project_id, expected=Phase.REVIEW, to=Phase.DONE)
        return Success(
            {
                "published": True,
                "kind": result.kind.value,
                "url": result.url,
                "already_there": result.already_there,
            }
        )

    async def _skip(self, job: JobRecord, decision: PublishDecision) -> Queue.Outcome:
        return await self._finish_without_publishing(job, decision.reason)

    async def _finish_without_publishing(self, job: JobRecord, reason: str) -> Queue.Outcome:
        await self._ledger.append_event(
            job.project_id, job.cycle, job.id, EventKind.PUBLISH_SKIPPED, {"reason": reason}
        )
        await self._projects.transition(job.project_id, expected=Phase.REVIEW, to=Phase.DONE)
        return Success({"published": False, "reason": reason})
