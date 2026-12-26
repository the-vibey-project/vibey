# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Answer a repeat straight from the store (sub-doctrine 8.e, issue #457)."""

from pathlib import Path

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.domain.engine.contracts.test_run_request import TestRunRequest
from vibey.domain.engine.models.answer_status import AnswerStatus
from vibey.domain.engine.models.reuse_verdict import ReuseVerdict
from vibey.domain.engine.models.test_run_result import TestRunResult
from vibey.domain.engine.services.interfaces.test_reuse_policy_interface import (
    TestReusePolicyInterface,
)
from vibey.domain.engine.services.test_run_key import TestRunKey
from vibey.infrastructure.engine.services.interfaces.reuse_fast_path_interface import (
    ReuseFastPathInterface,
)
from vibey.infrastructure.engine.services.interfaces.test_harness_run_store_interface import (
    TestHarnessRunStoreInterface,
)
from vibey.infrastructure.engine.services.interfaces.working_tree_digest_interface import (
    WorkingTreeDigestInterface,
)


class ReuseFastPath(ReuseFastPathInterface):
    """Reads the store and never writes it. A fresh, granted or coverage-collecting request is
    left to the instance, so `.coverage` is only ever restored under the machine lock."""

    def __init__(
        self,
        *,
        store: TestHarnessRunStoreInterface,
        digest: WorkingTreeDigestInterface,
        reuse: TestReusePolicyInterface,
        clock: ClockInterface,
        backend: str,
    ) -> None:
        self._store = store
        self._digest = digest
        self._reuse = reuse
        self._clock = clock
        self._backend = backend

    async def answer(self, request: TestRunRequest) -> TestRunResult | None:
        if request.fresh or request.grant or request.selection.collects_coverage:
            return None
        tree = await self._digest.digest(Path(request.cwd))
        key = TestRunKey.derive(tree, request.selection, request.environment)
        decision = self._reuse.decide(
            self._store.attempts_as_recorded(key),
            now=self._clock.now(),
            fresh=False,
            grant=False,
        )
        if decision.verdict is ReuseVerdict.EXECUTE:
            return None
        attempt = decision.attempt
        record = next(
            (
                found
                for found in self._store.attempts(key)
                if attempt is not None and str(found.run_id) == attempt.run_id
            ),
            None,
        )
        if record is None:
            return None  # the instance will say what is wrong, under the lock
        reused = decision.verdict is ReuseVerdict.REUSE
        return TestRunResult(
            request_id=request.request_id,
            status=AnswerStatus.REUSED if reused else AnswerStatus.PARKED,
            backend=self._backend,
            run_id=record.run_id,
            key=key,
            outcome=record.outcome,
            exit_code=record.exit_code,
            flaky=False,
            flaky_runs=(),
            recorded_at=record.finished_at if reused else None,
            tested_tree=record.tree_before if reused else None,
            output_tail=record.output_tail if reused else "",
            gate_reports=record.gate_reports if reused else (),
            detail=decision.reason,
            log_path=record.log_path if reused else None,
        )
