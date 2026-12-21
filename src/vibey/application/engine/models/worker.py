# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.domain.engine.services.job import Job


class Worker:
    """The lease -> execute -> ack loop. Workers are stateless: all durable
    state lives in JobRepository, so a worker can die at any point and a reaped
    job is simply claimed by someone else (non-negotiable #6: every handler must
    be idempotent under replay).

    The attempt bound is a ladder like any other, so it ends the way ADR-0024
    says every bounded ladder ends: in a park that advertises its grant. A job
    that burns its last attempt parks as ``attempts_exhausted`` with the number
    to type; it never becomes a ``failed`` row nobody was told about -- unless its
    last failures were all one failure, when more attempts cannot help and it parks
    on a ``defect`` gate instead (application/defect_triage.py).

    Every gate it raises is announced through `GateNoticeService`, which records
    whether anyone was told (application/gate_notices.py)."""

    ATTEMPTS_GRANT_KEY = "max_attempts"

    EXHAUSTED_GATE_KIND = Job.ATTEMPTS_EXHAUSTED_GATE_KIND
