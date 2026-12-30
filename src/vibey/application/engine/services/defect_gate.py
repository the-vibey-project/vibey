# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.services.interfaces.defect_gate_interface import DefectGateInterface
from vibey.domain.engine.models.defect_verdict import DefectVerdict
from vibey.domain.engine.services.defect import Defect
from vibey.domain.engine.services.job import Job


class DefectGate(DefectGateInterface):
    """The request a `defect` gate carries. Stateless."""

    def request(self, job: JobRecord, verdict: DefectVerdict) -> HumanGateRequest:
        signature = verdict.signature
        item = f" (work item {job.work_item_id!r})" if job.work_item_id is not None else ""
        return HumanGateRequest(
            kind=Job.DEFECT_GATE_KIND,
            prompt=(
                f"job {job.kind!r}{item} failed the same way on each of its last "
                f"{verdict.identical} attempts (of {job.attempts} so far) -- {signature.failure_class}: "
                f"{signature.excerpt} (signature {signature.digest}). More attempts will "
                "not change that, so none are offered. Fix the cause, then answer "
                f"--choice {Defect.DEFECT_REQUEUE} to run it again -- it parks here at once if "
                f"it fails the same way -- or --choice {Defect.DEFECT_ABANDON} to cancel it "
                "(work that depends on it will not run)."
            ),
            options=Defect.DEFECT_OPTIONS,
        )
