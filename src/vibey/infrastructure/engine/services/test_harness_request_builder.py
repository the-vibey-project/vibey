# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Turn a command line into a test-run request, in the requester's own interpreter (issue #457,
ADR-0045 sections 4 and 7)."""

from collections.abc import Mapping, Sequence
from datetime import timedelta
from pathlib import Path
from uuid import uuid4

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.domain.engine.contracts.test_run_request import TestRunRequest
from vibey.domain.engine.models.test_selection import TestSelection
from vibey.domain.engine.services.coverage_gate import CoverageGate
from vibey.infrastructure.engine.services.interfaces.environment_probe_interface import (
    EnvironmentProbeInterface,
)
from vibey.infrastructure.engine.services.interfaces.test_harness_request_builder_interface import (
    TestHarnessRequestBuilderInterface,
)
from vibey.infrastructure.engine.services.test_harness_settings import TestHarnessSettings


class TestHarnessRequestBuilder(TestHarnessRequestBuilderInterface):
    __test__ = False

    def __init__(
        self,
        *,
        settings: TestHarnessSettings,
        probe: EnvironmentProbeInterface,
        clock: ClockInterface,
        requester: str,
    ) -> None:
        self._settings = settings
        self._probe = probe
        self._clock = clock
        self._requester = requester

    async def build(
        self,
        *,
        cwd: Path,
        argv: Sequence[str],
        gates: Sequence[CoverageGate],
        fresh: bool,
        grant: bool,
        environ: Mapping[str, str],
    ) -> TestRunRequest:
        environment, env = await self._probe.probe(environ)
        requested_at = self._clock.now()
        return TestRunRequest(
            request_id=uuid4(),
            cwd=str(cwd.resolve()),
            selection=TestSelection(self._settings.command, tuple(argv), tuple(gates)),
            environment=environment,
            env=env,
            fresh=fresh,
            grant=grant,
            requested_at=requested_at,
            start_by=requested_at + timedelta(seconds=self._settings.queue_wait_seconds),
            requester=self._requester,
        )
