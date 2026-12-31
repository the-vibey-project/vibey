# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Durable ``review.collect`` handler (M7 task 7.2).

Holds the review conversation:
- Captures user verdicts (accept, changes, cancel)
- Turns free-text change requests into durable ``FindingRaised`` events
- Answers "why did you do X" questions by reading the ledger rather than
  re-asking the model.
- On accept or changes, enqueues ``review.triage`` to classify open findings.
"""

from uuid import uuid5

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.park import Park
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.human_gate_repository_interface import (
    HumanGateRepositoryInterface,
)
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.phase_ledger_interface import PhaseLedgerInterface
from vibey.application.engine.services.interfaces.review_collect_handler_interface import (
    ReviewCollectHandlerInterface,
)
from vibey.domain.engine.models.ambiguity import Ambiguity
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.severity import Severity
from vibey.domain.engine.models.user_verdict import UserVerdict
from vibey.domain.engine.services.job import Job
from vibey.domain.engine.services.projections import Projections


class ReviewCollectHandler(ReviewCollectHandlerInterface):
    def __init__(
        self,
        *,
        ledger: PhaseLedgerInterface,
        gates: HumanGateRepositoryInterface,
        jobs: JobRepositoryInterface,
        clock: ClockInterface,
    ) -> None:
        self._ledger = ledger
        self._gates = gates
        self._jobs = jobs
        self._clock = clock

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        if job.kind != "review.collect":
            return Failure(FailureClass.VIBEY, "expected review.collect job")

        gate = await self._gates.latest_for_job(job.id)
        if gate is None:
            request = HumanGateRequest(
                kind="approval",
                prompt=(
                    f"Review artifacts ready for cycle {job.cycle}. "
                    "Accept, request changes, or ask questions."
                ),
                options=(
                    UserVerdict.ACCEPT.value,
                    UserVerdict.CHANGES.value,
                    UserVerdict.CANCEL.value,
                ),
            )
            raised_gate = await self._gates.raise_gate(job.project_id, job.id, request)
            return Park(request, gate=raised_gate)

        if gate.answer is None:
            return Park(
                HumanGateRequest(
                    kind=gate.kind,
                    prompt=gate.prompt,
                    options=gate.options,
                    default_answer=gate.default_answer,
                )
            )

        answer_data = gate.answer
        if "question" in answer_data:
            question_text = str(answer_data["question"])
            events = await self._ledger.all_for_project(job.project_id)
            explanation = Projections.answer_why_question(events, question_text)
            return Success({"question": question_text, "answer": explanation})

        verdict_str = str(answer_data.get("verdict", "")).lower()

        if verdict_str == UserVerdict.CANCEL.value:
            return Success({"verdict": UserVerdict.CANCEL.value, "cancelled": True})

        findings_count = 0
        if verdict_str == UserVerdict.CHANGES.value:
            feedback = answer_data.get("feedback") or answer_data.get("changes") or ()
            items: list[str] = (
                [str(f) for f in feedback]
                if isinstance(feedback, list | tuple)
                else [str(feedback)]
                if str(feedback).strip()
                else []
            )

            for index, item_text in enumerate(items):
                findings_count += 1
                # Minted from the job and the request's position, not from a fresh uuid: a
                # redelivery raises the same finding again, which `build_deltas` and
                # `open_items` fold by id (the ledger itself does not dedupe, #1887), where
                # a random id raised every requested change a second time (finding F-8-3).
                # The position is in the id so two changes in one job cannot collide.
                fid = f"f_user_{job.cycle}_{uuid5(job.id, f'finding-{index}').hex[:8]}_{index}"
                await self._ledger.append_event(
                    project_id=job.project_id,
                    cycle=job.cycle,
                    job_id=job.id,
                    kind=EventKind.FINDING_RAISED,
                    payload={
                        "finding_id": fid,
                        "text": item_text,
                        "severity": Severity.MEDIUM.value,
                        "ambiguity": Ambiguity.NEEDS_CLARIFICATION.value,
                    },
                )

        if verdict_str == UserVerdict.ACCEPT.value:
            await self._close_requests(job)

        # On accept or changes, advance to triage
        await self._jobs.enqueue(
            EnqueueRequest(
                project_id=job.project_id,
                cycle=job.cycle,
                phase=Phase.REVIEW,
                kind="review.triage",
                idempotency_key=Job.idempotency_key(
                    job.project_id, job.cycle, "review.triage", str(job.id)
                ),
                requirement={"effort": Effort.HIGH.name.lower()},
            )
        )

        return Success(
            {
                "verdict": verdict_str,
                "findings_raised": findings_count,
            }
        )

    async def _close_requests(self, job: JobRecord) -> None:
        """Accepting closes the changes the person asked for earlier: they have seen what
        came back, and nothing else ever closes them. Failed checks are not theirs to close."""
        open_requests: dict[str, None] = {}
        for event in await self._ledger.all_for_project(job.project_id):
            finding_id = str(event.payload.get("finding_id", "")) if event.interpretable else ""
            if not finding_id.startswith("f_user_"):
                continue
            if event.kind is EventKind.FINDING_RAISED:
                open_requests[finding_id] = None
            elif event.kind is EventKind.FINDING_RESOLVED:
                open_requests.pop(finding_id, None)
        for finding_id in open_requests:
            await self._ledger.append_event(
                project_id=job.project_id,
                cycle=job.cycle,
                job_id=job.id,
                kind=EventKind.FINDING_RESOLVED,
                payload={"finding_id": finding_id, "resolution": "accepted at REVIEW"},
            )
