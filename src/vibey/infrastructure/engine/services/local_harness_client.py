# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The `local` backend's requester: write the request, start an instance for it, wait for the
answer (sub-doctrine 8.e, ADR-0045 sections 3 and 11, issue #458)."""

import asyncio
import time
from collections.abc import Mapping, Sequence
from pathlib import Path

from vibey.domain.engine.contracts.test_run_request import TestRunRequest
from vibey.domain.engine.models.answer_status import AnswerStatus
from vibey.domain.engine.models.test_run_result import TestRunResult
from vibey.domain.engine.services.coverage_gate import CoverageGate
from vibey.infrastructure.engine.services.interfaces.local_harness_client_interface import (
    LocalHarnessClientInterface,
)
from vibey.infrastructure.engine.services.interfaces.machine_lock_interface import (
    MachineLockInterface,
)
from vibey.infrastructure.engine.services.interfaces.reuse_fast_path_interface import (
    ReuseFastPathInterface,
)
from vibey.infrastructure.engine.services.interfaces.supervisor_spawner_interface import (
    SupervisorSpawnerInterface,
)
from vibey.infrastructure.engine.services.interfaces.test_harness_request_builder_interface import (
    TestHarnessRequestBuilderInterface,
)
from vibey.infrastructure.engine.services.interfaces.test_harness_run_store_interface import (
    TestHarnessRunStoreInterface,
)
from vibey.infrastructure.engine.services.interfaces.test_harness_settings_interface import (
    TestHarnessSettingsInterface,
)


class LocalHarnessClient(LocalHarnessClientInterface):
    """A requester that stops waiting says so: the run goes on, and the next identical request
    is answered from its record."""

    BACKEND = "local"
    STILL_GOING = "the run is still going; run the same command again to receive its result"

    def __init__(
        self,
        *,
        settings: TestHarnessSettingsInterface,
        store: TestHarnessRunStoreInterface,
        builder: TestHarnessRequestBuilderInterface,
        fast_path: ReuseFastPathInterface,
        spawner: SupervisorSpawnerInterface,
        lock: MachineLockInterface,
        environ: Mapping[str, str],
        config_path: Path | None = None,
        poll_seconds: float = 0.5,
    ) -> None:
        self._settings = settings
        self._store = store
        self._builder = builder
        self._fast_path = fast_path
        self._spawner = spawner
        self._lock = lock
        self._environ = environ
        self._config_path = config_path
        self._poll_seconds = poll_seconds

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
        request = await self._builder.build(
            cwd=cwd, argv=argv, gates=gates, fresh=fresh, grant=grant, environ=environ
        )
        answered: TestRunResult | None = await self._fast_path.answer(request)
        if answered is not None:
            return answered
        return await self.submit(request)

    async def submit(self, request: TestRunRequest) -> TestRunResult:
        self._store.ensure()
        request_file = self._store.put_request(request)
        deadline = time.monotonic() + self._settings.wait_seconds
        await self._spawner.spawn(
            request_file=request_file,
            config_path=self._config_path,
            log_path=self._store.supervisor_log_path(request.request_id),
            env=self._environ,
            cwd=self._settings.state_dir,
        )
        while True:
            answer: TestRunResult | None = self._store.answer(request.request_id)
            if answer is not None:
                return answer
            left = deadline - time.monotonic()
            if left <= 0:
                return self._still_running(request)
            await asyncio.sleep(min(self._poll_seconds, left))

    def _still_running(self, request: TestRunRequest) -> TestRunResult:
        detail = self.STILL_GOING
        holder = self._lock.holder()
        if holder is not None and "pid" in holder:
            detail += (
                f" (the machine's test lock is held by pid {holder['pid']}"
                f" since {holder.get('since')})"
            )
        return TestRunResult(
            request_id=request.request_id,
            status=AnswerStatus.STILL_RUNNING,
            backend=self.BACKEND,
            run_id=None,
            key=None,
            outcome=None,
            exit_code=None,
            flaky=False,
            flaky_runs=(),
            recorded_at=None,
            tested_tree=None,
            output_tail="",
            gate_reports=(),
            detail=detail,
            log_path=None,
        )
