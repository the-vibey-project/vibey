# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Test-run records, dead letters and their answers, with a strict codec (ADR-0045 section 9,
sub-doctrine 8.e, issue #447).

8.e: a run that crashes the harness, exceeds its bound or cannot be executed "is moved to a
dead-letter queue with its evidence, where a human or a repair lane can see it -- it is never retried
forever and never silently dropped".

A record is mutable only while it is running. Once terminal it is never rewritten, and an answer to a
dead letter is a separate object, never an edit: the discipline the ledger keeps, although these
records are not the ledger. A dead letter never carries a raw pass-through value: names and digests
only (ADR-0045, "Security impact").

Pure: no I/O. Storing records is the infrastructure's job.
"""

from __future__ import annotations

import dataclasses
import functools
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, ClassVar, Self
from uuid import UUID

from vibey.domain.engine.models.gate_report import GateReport
from vibey.domain.engine.models.machine_load import MachineLoad
from vibey.domain.engine.models.recorded_attempt import RecordedAttempt
from vibey.domain.engine.models.test_environment import TestEnvironment
from vibey.domain.engine.models.test_outcome import TestOutcome
from vibey.domain.engine.models.test_selection import TestSelection
from vibey.domain.engine.services.interfaces.test_run_record_interface import TestRunRecordInterface
from vibey.domain.engine.services.test_harness_protocol import TestHarnessProtocol

if TYPE_CHECKING:
    from vibey.domain.engine.models.dead_letter import DeadLetter
    from vibey.domain.engine.models.dead_letter_answer import DeadLetterAnswer
    from vibey.domain.engine.services.test_run_record_codec import TestRunRecordCodec

type TestRunValue = TestRunRecord | DeadLetter | DeadLetterAnswer


@dataclass(frozen=True, slots=True)
class TestRunRecord(TestRunRecordInterface):
    """One attempt at running a key: written when it starts, finished once, never rewritten."""

    RECORD_SCHEMA: ClassVar = "vibey.test.record/1"

    DEAD_LETTER_SCHEMA: ClassVar = "vibey.test.dead_letter/1"

    ANSWER_SCHEMA: ClassVar = "vibey.test.dead_letter_answer/1"

    @staticmethod
    def _aware(moment: datetime, name: str) -> None:
        if moment.utcoffset() is None:
            raise ValueError(f"{name} must be timezone-aware")

    __test__: ClassVar[bool] = False

    run_id: UUID
    request_id: UUID
    key: str
    attempt: int
    """0 means "not yet numbered": the store assigns it."""
    cwd: str
    selection: TestSelection
    environment: TestEnvironment
    requester: str
    instance: str
    pid: int
    delivery_count: int
    started_at: datetime
    tree_before: str
    load_before: MachineLoad | None
    log_path: str
    outcome: TestOutcome | None = None
    exit_code: int | None = None
    timed_out: bool = False
    reusable: bool = False
    tree_after: str | None = None
    finished_at: datetime | None = None
    duration_seconds: float | None = None
    load_after: MachineLoad | None = None
    output_tail: str = ""
    gate_reports: tuple[GateReport, ...] = ()
    detail: str = ""
    coverage_data: str | None = None

    def __post_init__(self) -> None:
        if self.attempt < 0:
            raise ValueError(f"attempt must be at least 0, got {self.attempt!r}")
        TestRunRecord._aware(self.started_at, "started_at")
        if self.outcome is None:
            if self.finished_at is not None or self.reusable:
                raise ValueError("a running record has no finished_at and is not reusable")
            return
        if self.finished_at is None:
            raise ValueError("a terminal record needs finished_at")
        TestRunRecord._aware(self.finished_at, "finished_at")
        if self.finished_at < self.started_at:
            raise ValueError("finished_at must not be before started_at")
        if self.reusable and not (
            self.outcome.is_reusable()
            and self.tree_after == self.tree_before
            and self.selection.reusable
        ):
            raise ValueError(
                "reusable needs a passed or failed outcome, an unchanged tree and a reusable selection"
            )

    def finish(
        self,
        *,
        outcome: TestOutcome,
        exit_code: int | None,
        timed_out: bool,
        tree_after: str | None,
        finished_at: datetime,
        duration_seconds: float | None,
        load_after: MachineLoad | None,
        output_tail: str,
        gate_reports: tuple[GateReport, ...],
        detail: str,
        coverage_data: str | None,
    ) -> Self:
        """The finished copy. Reusable only if the run gave an answer on the tree it started on."""
        if self.outcome is not None:
            raise ValueError("a terminal test-run record is never rewritten")
        return dataclasses.replace(
            self,
            outcome=outcome,
            exit_code=exit_code,
            timed_out=timed_out,
            reusable=outcome.is_reusable()
            and tree_after == self.tree_before
            and self.selection.reusable,
            tree_after=tree_after,
            finished_at=finished_at,
            duration_seconds=duration_seconds,
            load_after=load_after,
            output_tail=output_tail,
            gate_reports=gate_reports,
            detail=detail,
            coverage_data=coverage_data,
        )

    def as_attempt(self, *, answered: bool = False) -> RecordedAttempt:
        """The record as the reuse policy sees it."""
        return RecordedAttempt(
            str(self.run_id),
            self.attempt,
            self.outcome,
            self.finished_at,
            self.reusable,
            answered,
        )

    _LOAD_KEYS: ClassVar = frozenset({"load1", "load5", "load15", "cpu_count"})

    @classmethod
    @functools.cache
    def _record_keys(cls) -> frozenset[str]:
        return frozenset({"schema"} | {f.name for f in dataclasses.fields(TestRunRecord)})

    @classmethod
    @functools.cache
    def _dead_letter_keys(cls) -> frozenset[str]:
        from vibey.domain.engine.models.dead_letter import DeadLetter

        return frozenset({"schema"} | {f.name for f in dataclasses.fields(DeadLetter)})

    @classmethod
    @functools.cache
    def _answer_keys(cls) -> frozenset[str]:
        from vibey.domain.engine.models.dead_letter_answer import DeadLetterAnswer

        return frozenset({"schema"} | {f.name for f in dataclasses.fields(DeadLetterAnswer)})

    @classmethod
    @functools.cache
    def test_run_record_codec(cls) -> TestRunRecordCodec:
        from vibey.domain.engine.services.test_run_record_codec import TestRunRecordCodec

        return TestRunRecordCodec(TestHarnessProtocol.test_harness_codec())

    """The record codec over the shared message codec."""
