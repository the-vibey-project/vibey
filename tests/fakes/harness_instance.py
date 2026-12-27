# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A harness instance that answers from a script (implements `HarnessInstanceInterface`)."""

import asyncio
import dataclasses
from collections.abc import Sequence
from datetime import UTC, datetime
from uuid import uuid4

from vibey.domain.engine.contracts.test_run_request import TestRunRequest
from vibey.domain.engine.models.answer_status import AnswerStatus
from vibey.domain.engine.models.test_outcome import TestOutcome
from vibey.domain.engine.models.test_run_result import TestRunResult


class ScriptedHarnessInstance:
    def __init__(
        self,
        results: Sequence[TestRunResult] = (),
        *,
        backend: str = "memory",
        block_until_abandoned: bool = False,
    ) -> None:
        self._results = list(results)
        self._backend = backend
        self._block_until_abandoned = block_until_abandoned
        self._abandon = asyncio.Event()
        self._release = asyncio.Event()
        self.handled: list[tuple[TestRunRequest, int]] = []
        self.abandoned = 0
        self.started = asyncio.Event()
        self.fail_next: BaseException | None = None

    async def handle(self, request: TestRunRequest, *, delivery_count: int = 0) -> TestRunResult:
        self.handled.append((request, delivery_count))
        self.started.set()
        if self.fail_next is not None:
            failure, self.fail_next = self.fail_next, None
            raise failure
        if self._block_until_abandoned:
            waits = [asyncio.create_task(e.wait()) for e in (self._abandon, self._release)]
            await asyncio.wait(waits, return_when=asyncio.FIRST_COMPLETED)
            for task in waits:
                task.cancel()
        if self._abandon.is_set():
            self._abandon.clear()
            return dataclasses.replace(
                self._passed(request),
                outcome=TestOutcome.ABANDONED,
                exit_code=None,
                output_tail="",
            )
        if self._results:
            return dataclasses.replace(self._results.pop(0), request_id=request.request_id)
        return self._passed(request)

    def release(self) -> None:
        """Let a blocked run finish with its ordinary answer."""
        self._block_until_abandoned = False
        self._release.set()

    async def abandon_current(self) -> None:
        self.abandoned += 1
        self._abandon.set()

    def _passed(self, request: TestRunRequest) -> TestRunResult:
        return TestRunResult(
            request_id=request.request_id,
            status=AnswerStatus.EXECUTED,
            backend=self._backend,
            run_id=uuid4(),
            key="0" * 64,
            outcome=TestOutcome.PASSED,
            exit_code=0,
            flaky=False,
            flaky_runs=(),
            recorded_at=datetime(2026, 1, 1, tzinfo=UTC),
            tested_tree="wt1:" + "0" * 64,
            output_tail="1 passed\n",
            gate_reports=(),
            detail="",
            log_path=None,
        )
