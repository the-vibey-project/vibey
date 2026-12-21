# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.application.engine.services.defect_triage import DefectTriage
from vibey.application.engine.services.gate_notice_service import GateNoticeService
from vibey.application.engine.services.interfaces.defect_triage_interface import (
    DefectTriageInterface,
)
from vibey.application.engine.services.interfaces.gate_notice_service_interface import (
    GateNoticeServiceInterface,
)
from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
from vibey.bootstrap.engine.services.interfaces.worker_gate_seams_interface import (
    WorkerGateSeamsInterface,
)
from vibey.domain.engine.models.queue_defect_config import (
    QueueDefectConfig,
)


class WorkerGateSeams(WorkerGateSeamsInterface):
    """The gate-notice service and defect triage one project's worker composes.

    Every worker builder asks this, so a design-only worker announces and records its gates
    exactly as the full one does. The defect threshold is the queue's declared policy
    (`[queue.defect]`, resolved once by `build_app`); a harness with no database gets a
    notice service that sends and says but records nothing, and no triage.
    """

    def compose(
        self, resources: object, logger: LoggerInterface
    ) -> tuple[GateNoticeServiceInterface, DefectTriageInterface | None]:
        notices = GateNoticeService(
            sink=getattr(resources, "notifications", None),
            store=getattr(resources, "gate_notice_store", None),
            logger=logger,
        )
        history = getattr(resources, "job_failures", None)
        if history is None:
            return notices, None
        policy: QueueDefectConfig = getattr(resources, "queue_defect", QueueDefectConfig())
        return notices, DefectTriage(
            history=history, logger=logger, threshold=policy.identical_failures
        )
