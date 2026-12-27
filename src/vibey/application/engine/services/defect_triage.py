# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A grant, or a defect: what an exhausted job's gate offers.

A job that burns its last attempt parks on a gate (ADR-0024), and until now that gate
always offered more attempts -- `attempts_exhausted` from the worker, `escalation_exhausted`
from build.implement's effort ladder -- however the attempts had failed. On one project the
operator granted attempts six times on two jobs that failed identically every time.

So the worker records every failure (`JobFailed`, with its signature: domain/defect.py),
and before it raises a grant-offering gate it reads the job's last `[queue.defect]
identical_failures` back. When they are one failure, it raises a `defect` gate instead: the
signature and how many attempts shared it, and two answers that offer nothing more --
`requeue` to run the job once more after a fix has landed, `abandon` to cancel it. Varied
failures keep the grant: they may yet succeed.

Every step fails open to the old behaviour. A failure that cannot be recorded, or history
that cannot be read, is said at warning and leaves the gate a grant: a person is still
asked, and nothing is concluded from a record nobody could read (10.f).
"""

from __future__ import annotations

import functools

from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.services.defect_gate import DefectGate
from vibey.application.engine.services.interfaces.defect_gate_interface import DefectGateInterface
from vibey.application.engine.services.interfaces.defect_triage_interface import (
    DefectTriageInterface,
)
from vibey.application.engine.services.interfaces.job_failure_history_interface import (
    JobFailureHistoryInterface,
)
from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.services.defect import Defect
from vibey.domain.engine.services.interfaces.failure_normalizer_interface import (
    FailureNormalizerInterface,
)
from vibey.domain.engine.services.interfaces.repeated_failure_policy_interface import (
    RepeatedFailurePolicyInterface,
)
from vibey.domain.engine.services.job import Job


class DefectTriage(DefectTriageInterface):
    """Records each failure of a job, and decides at exhaustion between a grant and a
    `defect` gate."""

    @classmethod
    @functools.cache
    def defect_gate(cls) -> DefectGate:
        return DefectGate()

    def __init__(
        self,
        *,
        history: JobFailureHistoryInterface,
        logger: LoggerInterface,
        threshold: int = Defect.DEFAULT_IDENTICAL_FAILURES,
        normalizer: FailureNormalizerInterface = Defect.failure_normalizer(),
        policy: RepeatedFailurePolicyInterface = Defect.repeated_failure_policy(),
        gate: DefectGateInterface | None = None,
    ) -> None:
        if gate is None:
            gate = DefectTriage.defect_gate()
        self._history = history
        self._log = logger
        self._threshold = threshold
        self._normalizer = normalizer
        self._policy = policy
        self._gate = gate

    async def record(self, job: JobRecord, failure_class: FailureClass, detail: str) -> None:
        signature = self._normalizer.signature(failure_class.value, detail)
        try:
            await self._history.record(job, signature, detail=detail)
        except Exception as exc:  # noqa: BLE001 - an unrecorded failure must not lose the job
            self._log.warning(
                "job.failure_unrecorded",
                job_id=str(job.id),
                project_id=str(job.project_id),
                kind=job.kind,
                signature=signature.digest,
                error=repr(exc),
            )

    async def triage(self, job: JobRecord, request: HumanGateRequest) -> HumanGateRequest:
        if (
            request.kind not in Job.GRANT_EXHAUSTION_KINDS
            or self._threshold < Defect.MIN_IDENTICAL_FAILURES
        ):
            return request
        try:
            recent = await self._history.recent(job, limit=self._threshold)
        except Exception as exc:  # noqa: BLE001 - unread history leaves the grant in place
            self._log.warning(
                "job.failure_history_unreadable",
                job_id=str(job.id),
                project_id=str(job.project_id),
                kind=job.kind,
                error=repr(exc),
            )
            return request
        verdict = self._policy.judge(recent, threshold=self._threshold)
        if verdict is None:
            return request
        self._log.warning(
            "job.defect",
            job_id=str(job.id),
            project_id=str(job.project_id),
            kind=job.kind,
            signature=verdict.signature.digest,
            failure_class=verdict.signature.failure_class,
            identical=verdict.identical,
            instead_of=request.kind,
        )
        return self._gate.request(job, verdict)
