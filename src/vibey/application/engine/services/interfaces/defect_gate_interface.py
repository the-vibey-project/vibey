# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Defect triage's seams: where a job's failures are kept, and the service that decides,
at exhaustion, between a grant and a `defect` gate.

Mirrors `vibey/application/defect_triage.py` (ADR-0016). Interfaces declare; they never
consume.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
    from vibey.application.engine.contracts.job_record import JobRecord
    from vibey.domain.engine.models.defect_verdict import DefectVerdict


@runtime_checkable
class DefectGateInterface(Protocol):
    """The request a `defect` gate carries: the signature, how many attempts shared it, and
    answers that offer no more attempts."""

    def request(self, job: JobRecord, verdict: DefectVerdict) -> HumanGateRequest: ...
