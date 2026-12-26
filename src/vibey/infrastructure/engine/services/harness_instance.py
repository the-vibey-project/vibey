# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Run a request once, answer repeats, and dead-letter what dies (sub-doctrine 8.e, ADR-0045
sections 2 to 9, issue #455). Both backends feed requests to this one class."""

import dataclasses
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path
from uuid import UUID, uuid4

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.domain.engine.contracts.test_run_request import TestRunRequest
from vibey.domain.engine.models.answer_status import AnswerStatus
from vibey.domain.engine.models.dead_letter import DeadLetter
from vibey.domain.engine.models.gate_report import GateReport
from vibey.domain.engine.models.reuse_decision import ReuseDecision
from vibey.domain.engine.models.reuse_verdict import ReuseVerdict
from vibey.domain.engine.models.test_outcome import TestOutcome
from vibey.domain.engine.models.test_run_result import TestRunResult
from vibey.domain.engine.services.interfaces.test_outcome_policy_interface import (
    TestOutcomePolicyInterface,
)
from vibey.domain.engine.services.interfaces.test_reuse_policy_interface import (
    TestReusePolicyInterface,
)
from vibey.domain.engine.services.test_run_key import TestRunKey
from vibey.domain.engine.services.test_run_record import TestRunRecord
from vibey.infrastructure.engine.services.interfaces.coverage_data_keeper_interface import (
    CoverageDataKeeperInterface,
)
from vibey.infrastructure.engine.services.interfaces.coverage_gates_interface import (
    CoverageGatesInterface,
)
from vibey.infrastructure.engine.services.interfaces.harness_child_environment_interface import (
    HarnessChildEnvironmentInterface,
)
from vibey.infrastructure.engine.services.interfaces.harness_instance_interface import (
    HarnessInstanceInterface,
)
from vibey.infrastructure.engine.services.interfaces.machine_lock_hold_interface import (
    MachineLockHoldInterface,
)
from vibey.infrastructure.engine.services.interfaces.machine_lock_interface import (
    MachineLockInterface,
)
from vibey.infrastructure.engine.services.interfaces.test_harness_run_executor_interface import (
    TestHarnessRunExecutorInterface,
)
from vibey.infrastructure.engine.services.interfaces.test_harness_run_store_interface import (
    TestHarnessRunStoreInterface,
)
from vibey.infrastructure.engine.services.interfaces.working_tree_digest_interface import (
    WorkingTreeDigestInterface,
)
from vibey.infrastructure.engine.services.test_harness_settings import TestHarnessSettings


class HarnessInstance(HarnessInstanceInterface):
    """One instance per process. Every answer is stored before it is returned, except an
    abandoned one, so a redelivery runs that again. One `handle` at a time: a second one waits
    for the machine lock like any other requester."""

    UNKEYED = "unkeyed"
    DIED = "the instance recording this run died before it finished"
    SATURATED = "the machine's test lock was not free before start_by"
    ABANDONED_BEFORE_START = "abandoned before the run started"

    def __init__(
        self,
        *,
        settings: TestHarnessSettings,
        store: TestHarnessRunStoreInterface,
        lock: MachineLockInterface,
        digest: WorkingTreeDigestInterface,
        executor: TestHarnessRunExecutorInterface,
        child_env: HarnessChildEnvironmentInterface,
        gates: CoverageGatesInterface,
        keeper: CoverageDataKeeperInterface,
        reuse: TestReusePolicyInterface,
        outcomes: TestOutcomePolicyInterface,
        clock: ClockInterface,
        instance_environ: Mapping[str, str],
        backend: str,
        pid: int,
    ) -> None:
        self._settings = settings
        self._store = store
        self._lock = lock
        self._digest = digest
        self._executor = executor
        self._child_env = child_env
        self._gates = gates
        self._keeper = keeper
        self._reuse = reuse
        self._outcomes = outcomes
        self._clock = clock
        self._instance_environ = instance_environ
        self._backend = backend
        self._pid = pid
        self._abandoned = False

    async def abandon_current(self) -> None:
        self._abandoned = True
        await self._executor.stop()

    async def handle(self, request: TestRunRequest, *, delivery_count: int = 0) -> TestRunResult:
        # Cleared here, before any await: an abandon that arrives while this request waits for
        # the lock or hashes the tree must still stop it from starting.
        self._abandoned = False
        now = self._clock.now()
        answered = self._answered(request.request_id)
        if answered is not None:
            return answered
        refusal = self._refusal(request)
        if refusal is not None:
            return self._stored(self._refuse(request, refusal, now))
        hold = await self._lock.acquire(
            timeout_seconds=max(0.0, (request.start_by - now).total_seconds()),
            holder={
                "run_id": None,
                "request_id": str(request.request_id),
                "cwd": request.cwd,
                "backend": self._backend,
            },
        )
        if hold is None:
            return self._stored(
                self._result(request, AnswerStatus.SATURATED, detail=self.SATURATED)
            )
        try:
            return await self._locked(request, hold, now, delivery_count)
        finally:
            hold.release()

    async def _locked(
        self,
        request: TestRunRequest,
        hold: MachineLockHoldInterface,
        now: datetime,
        delivery_count: int,
    ) -> TestRunResult:
        self._sweep(now)
        self._store.prune(older_than=now - self._settings.retention)
        # A request redelivered after its instance died is answered from that crash, not rerun.
        answered = self._answered(request.request_id)
        if answered is not None:
            return answered
        tree = await self._digest.digest(Path(request.cwd))
        key = TestRunKey.derive(tree, request.selection, request.environment)
        decision = self._reuse.decide(
            self._store.attempts_as_recorded(key),
            now=self._clock.now(),
            fresh=request.fresh,
            grant=request.grant,
        )
        if decision.verdict is ReuseVerdict.PARKED:
            return self._stored(self._parked(request, key, decision))
        if decision.verdict is ReuseVerdict.REUSE:
            return self._stored(self._reused(request, key, decision))
        if self._abandoned:
            return self._result(
                request,
                AnswerStatus.EXECUTED,
                run_id=uuid4(),
                key=key,
                outcome=TestOutcome.ABANDONED,
                detail=self.ABANDONED_BEFORE_START,
            )
        return await self._execute(request, hold, now, delivery_count, tree, key, decision)

    async def _execute(
        self,
        request: TestRunRequest,
        hold: MachineLockHoldInterface,
        now: datetime,
        delivery_count: int,
        tree: str,
        key: str,
        decision: ReuseDecision,
    ) -> TestRunResult:
        run_id = uuid4()
        cwd = Path(request.cwd)
        log_path = self._store.log_path(run_id)
        record = self._store.begin(
            TestRunRecord(
                run_id=run_id,
                request_id=request.request_id,
                key=key,
                attempt=0,
                cwd=request.cwd,
                selection=request.selection,
                environment=request.environment,
                requester=request.requester,
                instance=self._settings.instance,
                pid=self._pid,
                delivery_count=delivery_count,
                started_at=now,
                tree_before=tree,
                load_before=None,
                log_path=str(log_path),
            )
        )
        data_dir = self._store.data_dir(run_id)
        data_file = data_dir / ".coverage"
        env = self._child_env.build(
            instance_environ=self._instance_environ,
            request_env=request.env,
            run_id=run_id,
            coverage_file=data_file,
        )
        ran = await self._executor.run(
            argv=request.selection.command + request.selection.argv,
            cwd=cwd,
            env=env,
            bound_seconds=self._settings.run_bound_seconds,
            log_path=log_path,
            pass_fds=(hold.fd,),
        )
        reports: tuple[GateReport, ...] = ()
        clean = ran.exit_code == 0 and not ran.timed_out and not ran.unexecutable
        if clean and request.selection.gates:
            reports = await self._gates.check(
                cwd=cwd, data_file=data_file, gates=request.selection.gates, env=env
            )
        tree_after = await self._digest.digest(cwd)
        kept = None
        if request.selection.collects_coverage:
            kept = self._keeper.keep(data_file=data_file, keep_dir=data_dir)
        if kept is not None:
            self._keeper.restore(kept=kept, cwd=cwd)
        if self._abandoned:
            outcome = TestOutcome.ABANDONED
        elif ran.unexecutable:
            outcome = TestOutcome.UNEXECUTABLE
        else:
            outcome = self._outcomes.classify(
                ran.exit_code,
                timed_out=ran.timed_out,
                gate_failures=sum(not report.passed for report in reports),
            )
        self._abandoned = False
        finished = dataclasses.replace(record, load_before=ran.load_before).finish(
            outcome=outcome,
            exit_code=ran.exit_code,
            timed_out=ran.timed_out,
            tree_after=tree_after,
            finished_at=self._clock.now(),
            duration_seconds=ran.duration_seconds,
            load_after=ran.load_after,
            output_tail=ran.output_tail,
            gate_reports=reports,
            detail=ran.detail,
            coverage_data=None if kept is None else str(kept),
        )
        self._store.finish(finished)
        if outcome.is_dead_letter():
            self._store.dead_letter(
                DeadLetter.from_request(
                    request,
                    run_id=run_id,
                    outcome=outcome,
                    reason=ran.detail or outcome.value,
                    record=finished,
                    at=now,
                )
            )
        result = self._result(
            request,
            AnswerStatus.EXECUTED,
            run_id=run_id,
            key=key,
            outcome=outcome,
            exit_code=ran.exit_code,
            flaky=decision.flaky,
            flaky_runs=decision.flaky_runs,
            recorded_at=finished.finished_at,
            tested_tree=tree,
            output_tail=ran.output_tail,
            gate_reports=reports,
            detail=ran.detail,
            log_path=finished.log_path,
        )
        return result if outcome is TestOutcome.ABANDONED else self._stored(result)

    # -- answers -----------------------------------------------------------------------------

    def _answered(self, request_id: UUID) -> TestRunResult | None:
        found: TestRunResult | None = self._store.answer(request_id)
        if found is None or found.outcome is TestOutcome.ABANDONED:
            return None
        return found

    def _stored(self, result: TestRunResult) -> TestRunResult:
        self._store.put_answer(result)
        return result

    def _refusal(self, request: TestRunRequest) -> str | None:
        cwd = Path(request.cwd)
        root = self._settings.root.resolve()
        if not cwd.exists() or not cwd.resolve().is_relative_to(root):
            return "the request's cwd is outside this instance's root"
        for name, _ in request.env:
            if not self._settings.pass_env.matches(name):
                return f"the request passes a variable this instance does not accept: {name}"
        if request.selection.command != self._settings.command:
            return "the request's command differs from this instance's configured command"
        return None

    def _refuse(self, request: TestRunRequest, reason: str, now: datetime) -> TestRunResult:
        run_id = uuid4()
        self._store.dead_letter(
            DeadLetter.from_request(
                request,
                run_id=run_id,
                outcome=TestOutcome.UNEXECUTABLE,
                reason=reason,
                record=None,
                at=now,
            )
        )
        return self._result(
            request,
            AnswerStatus.EXECUTED,
            run_id=run_id,
            key=self.UNKEYED,
            outcome=TestOutcome.UNEXECUTABLE,
            detail=reason,
        )

    def _sweep(self, now: datetime) -> None:
        """The machine lock is held, so whoever recorded a `running` attempt is dead."""
        for record in self._store.running():
            finished = record.finish(
                outcome=TestOutcome.CRASHED,
                exit_code=None,
                timed_out=False,
                tree_after=None,
                finished_at=now,
                duration_seconds=None,
                load_after=None,
                output_tail=self._executor.tail(Path(record.log_path)),
                gate_reports=(),
                detail=self.DIED,
                coverage_data=None,
            )
            self._store.finish(finished)
            self._store.dead_letter(
                DeadLetter(
                    run_id=record.run_id,
                    request_id=record.request_id,
                    cwd=record.cwd,
                    selection=record.selection,
                    env_names=tuple(name for name, _ in record.environment.env),
                    requester=record.requester,
                    outcome=TestOutcome.CRASHED,
                    reason=finished.detail,
                    record=finished,
                    dead_lettered_at=now,
                )
            )
            if self._store.answer(record.request_id) is None:
                self._store.put_answer(
                    TestRunResult(
                        request_id=record.request_id,
                        status=AnswerStatus.EXECUTED,
                        backend=self._backend,
                        run_id=record.run_id,
                        key=record.key,
                        outcome=TestOutcome.CRASHED,
                        exit_code=None,
                        flaky=False,
                        flaky_runs=(),
                        recorded_at=now,
                        tested_tree=record.tree_before,
                        output_tail=finished.output_tail,
                        gate_reports=(),
                        detail=finished.detail,
                        log_path=record.log_path,
                    )
                )

    def _record_of(self, key: str, decision: ReuseDecision) -> TestRunRecord:
        attempt = decision.attempt
        records: tuple[TestRunRecord, ...] = self._store.attempts(key)
        for record in records:
            if attempt is not None and str(record.run_id) == attempt.run_id:
                return record
        raise ValueError(f"the decision names an attempt the store does not hold for key {key}")

    def _parked(self, request: TestRunRequest, key: str, decision: ReuseDecision) -> TestRunResult:
        record = self._record_of(key, decision)
        return self._result(
            request,
            AnswerStatus.PARKED,
            run_id=record.run_id,
            key=key,
            outcome=record.outcome,
            exit_code=record.exit_code,
            detail=decision.reason,
        )

    def _reused(self, request: TestRunRequest, key: str, decision: ReuseDecision) -> TestRunResult:
        record = self._record_of(key, decision)
        if request.selection.collects_coverage:
            kept = None if record.coverage_data is None else Path(record.coverage_data)
            self._keeper.restore(kept=kept, cwd=Path(request.cwd))
        return self._result(
            request,
            AnswerStatus.REUSED,
            run_id=record.run_id,
            key=key,
            outcome=record.outcome,
            exit_code=record.exit_code,
            recorded_at=record.finished_at,
            tested_tree=record.tree_before,
            output_tail=record.output_tail,
            gate_reports=record.gate_reports,
            detail=decision.reason,
            log_path=record.log_path,
        )

    def _result(
        self,
        request: TestRunRequest,
        status: AnswerStatus,
        *,
        run_id: UUID | None = None,
        key: str | None = None,
        outcome: TestOutcome | None = None,
        exit_code: int | None = None,
        flaky: bool = False,
        flaky_runs: tuple[str, ...] = (),
        recorded_at: datetime | None = None,
        tested_tree: str | None = None,
        output_tail: str = "",
        gate_reports: tuple[GateReport, ...] = (),
        detail: str = "",
        log_path: str | None = None,
    ) -> TestRunResult:
        return TestRunResult(
            request_id=request.request_id,
            status=status,
            backend=self._backend,
            run_id=run_id,
            key=key,
            outcome=outcome,
            exit_code=exit_code,
            flaky=flaky,
            flaky_runs=flaky_runs,
            recorded_at=recorded_at,
            tested_tree=tested_tree,
            output_tail=output_tail,
            gate_reports=gate_reports,
            detail=detail,
            log_path=log_path,
        )
