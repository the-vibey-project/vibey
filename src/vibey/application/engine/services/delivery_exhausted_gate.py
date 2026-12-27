# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.services.interfaces.delivery_exhausted_gate_interface import (
    DeliveryExhaustedGateInterface,
)
from vibey.domain.engine.services.job import Job
from vibey.domain.engine.services.reap_verdict import ReapVerdict


class DeliveryExhaustedGate(DeliveryExhaustedGateInterface):
    """The gate a lease reap raises when a job's attempts are spent (ADR-0044 §8)."""

    def request(self, *, kind: str, verdict: ReapVerdict) -> HumanGateRequest:
        return HumanGateRequest(
            kind=Job.DELIVERY_EXHAUSTED_GATE_KIND,
            prompt=(
                f"job {kind!r} ({verdict.subject}) was handed out {int(verdict.measured)} "
                f"time(s), its limit of {int(verdict.threshold)}, and each time its worker "
                "stopped without settling it: no ack, no nack, and no heartbeat before the "
                "lease ran out. Nothing retries it on its own. Answer anything to deliver it "
                "once more -- one attempt is refunded -- or fix what kills its worker first."
            ),
        )
