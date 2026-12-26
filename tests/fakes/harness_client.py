# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""A requester that answers from a script (implements `HarnessClientInterface`)."""

import dataclasses
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

from vibey.domain.engine.contracts.test_run_request import TestRunRequest
from vibey.domain.engine.models.answer_status import AnswerStatus
from vibey.domain.engine.models.test_outcome import TestOutcome
from vibey.domain.engine.models.test_run_result import TestRunResult
from vibey.domain.engine.services.coverage_gate import CoverageGate


class ScriptedHarnessClient:
    def __init__(self, results: Sequence[TestRunResult] = (), *, backend: str = "memory") -> None:
        self._results = list(results)
        self._backend = backend
        self.requests: list[dict[str, object]] = []
        self.submitted: list[TestRunRequest] = []
        self.fail_next: BaseException | None = None

    async def request(
        self,
        *,
        cwd: Path,
        argv: Sequence[str],
        gates: Sequence[CoverageGate],
        fresh: bool,
        grant: bool = False,
        environ: Mapping[str, str],
    ) -> TestRunResult:
        self.requests.append(
            {
                "cwd": cwd,
                "argv": tuple(argv),
                "gates": tuple(gates),
                "fresh": fresh,
                "grant": grant,
                "environ": dict(environ),
            }
        )
        return self._answer(uuid4())

    async def submit(self, request: TestRunRequest) -> TestRunResult:
        self.submitted.append(request)
        return self._answer(request.request_id)

    def _answer(self, request_id: UUID) -> TestRunResult:
        if self.fail_next is not None:
            failure, self.fail_next = self.fail_next, None
            raise failure
        if self._results:
            return dataclasses.replace(self._results.pop(0), request_id=request_id)
        return TestRunResult(
            request_id=request_id,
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
