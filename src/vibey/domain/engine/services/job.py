# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import hashlib
from datetime import timedelta
from typing import Final
from uuid import UUID

from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.unrecognized_job_state import UnrecognizedJobState
from vibey.domain.engine.services.interfaces.job_interface import JobInterface
from vibey.domain.engine.services.interfaces.stored_value_parser_interface import (
    StoredValueParserInterface,
)
from vibey.domain.engine.services.stored_value_parser import StoredValueParser

type StoredJobState = JobState | UnrecognizedJobState


class Job(JobInterface):
    """The module-level members that lived in `vibey.domain.engine.services.job`."""

    """What a stored job state reads as: a member, or the text of one this vibey does
not know."""

    JOB_STATE_PARSER: Final[StoredValueParserInterface[JobState, UnrecognizedJobState]] = (
        StoredValueParser(JobState, UnrecognizedJobState)
    )

    """The parser every reader of `job.state` shares. Stateless."""

    ATTEMPTS_EXHAUSTED_GATE_KIND: Final = "attempts_exhausted"

    """The worker's gate when a job's handler failed on every attempt (ADR-0024)."""

    DELIVERY_EXHAUSTED_GATE_KIND: Final = "delivery_exhausted"

    """The queue reaper's gate when a job's worker died on every attempt (ADR-0056)."""

    ESCALATION_EXHAUSTED_GATE_KIND: Final = "escalation_exhausted"

    """build.implement's gate when its effort ladder is spent (ADR-0024): a grant of attempts."""

    DEFECT_GATE_KIND: Final = "defect"

    """The worker's gate, in place of a grant, when a job's last failures were all the same one.

More attempts cannot change an outcome that has repeated identically, so this gate offers
none: `DEFECT_OPTIONS` -- run it again once a fix has landed, or abandon it."""

    PLAN_REVIEW_GATE_KIND: Final = "plan_review"

    """`[build] review_plan`: BUILD waits for a person to read the plan and its commands."""

    FOREIGN_BRANCH_GATE_KIND: Final = "foreign_branch"

    """BUILD's gate when a branch it meant to create or reuse cannot be proved to be this
project's own (`ForeignBranchRefused`). Retrying cannot change whose branch it is, so the
job parks at once: a person checks the branch, moves it aside, and answers to retry."""

    HANDOFF_INPUTS_GATE_KIND: Final = "handoff_inputs_missing"

    """A handed-off BUILD run cannot be given exactly the run inputs the run it replaces was given
(SP-LOOPS Phase 3c): a person decides, never a silent partial."""

    LOOP_CAPABILITIES_GATE_KIND: Final = "loop_capabilities_unresolved"

    """A BUILD run for a loop that takes the capability snapshot cannot be given it (SP-LOOPS Phase 4,
R9): a marketplace not locked or not what its lock says, a `[loops]` table that cannot be read, or
a document that cannot be written. The run never starts without its snapshot; a person fixes the
cause (`vibey loops marketplace update NAME`, or their `[loops]`) and answers to retry."""

    NO_USABLE_ENGINE_GATE_KIND: Final = "no_usable_engine"

    """The worker's gate when no engine can take a job and waiting cannot change that
    (ADR-0143): the prompt gives each engine's reason."""

    UNSTARTABLE_GATE_KIND: Final = "gate_command_unstartable"

    """A gate command never started: its program is missing, not permitted or not an
executable. Only the operator can fix that, so no repair is bought; `requeue` runs the job
again and `abandon` cancels it."""

    UNREADABLE_REPLY_GATE_KIND: Final = "model_reply_unreadable"

    """A model was asked twice for JSON and neither reply could be read. The replies are kept
and named in the prompt; `requeue` buys another pair of sessions and `abandon` cancels."""

    QUEUE_GATE_KINDS: Final = frozenset(
        {
            UNREADABLE_REPLY_GATE_KIND,
            UNSTARTABLE_GATE_KIND,
            ATTEMPTS_EXHAUSTED_GATE_KIND,
            DELIVERY_EXHAUSTED_GATE_KIND,
            DEFECT_GATE_KIND,
            NO_USABLE_ENGINE_GATE_KIND,
        }
    )

    """The gates whose answer answers nothing the job's handler asked: those the queue raises
on a job's behalf, and `gate_command_unstartable`, which only says the machine is fixed.

Answering one buys the job another delivery and answers nothing its handler asked, so a
handler's own gate lookup never returns one (`HumanGateRepository.latest_for_job`). Only the
worker, which raised them, reads them back -- for the attempt grant an answer may carry --
and build.implement's ladder, which runs a `defect` gate's requeue at its top effort.
"""

    GRANT_EXHAUSTION_KINDS: Final = frozenset(
        {ATTEMPTS_EXHAUSTED_GATE_KIND, ESCALATION_EXHAUSTED_GATE_KIND}
    )

    """The exhaustion gates that offer more attempts. The worker checks each against the job's
recorded failures before raising it: identical failures raise `DEFECT_GATE_KIND` instead."""

    @staticmethod
    def backoff(
        attempt: int,
        *,
        base: timedelta = timedelta(seconds=2),
        cap: timedelta = timedelta(minutes=15),
    ) -> timedelta:
        if attempt < 0:
            attempt = 0
        capped_attempt = min(attempt, 32)
        multiplier: int = 2**capped_attempt
        delay = base * multiplier
        return min(delay, cap)

    @staticmethod
    def idempotency_key(project_id: UUID, cycle: int, kind: str, subject: str) -> str:
        raw = f"{project_id}:{cycle}:{kind}:{subject}".encode()
        return hashlib.sha256(raw).hexdigest()
