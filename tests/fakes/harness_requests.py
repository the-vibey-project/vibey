# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Request building and repeat answers without I/O (implements
`TestHarnessRequestBuilderInterface` and `ReuseFastPathInterface`)."""

import dataclasses
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

from vibey.domain.engine.contracts.test_run_request import TestRunRequest
from vibey.domain.engine.models.test_environment import TestEnvironment
from vibey.domain.engine.models.test_run_result import TestRunResult
from vibey.domain.engine.models.test_selection import TestSelection
from vibey.domain.engine.services.coverage_gate import CoverageGate
from vibey.domain.engine.services.env_name_patterns import EnvNamePatterns


class FixedRequestBuilder:
    def __init__(
        self,
        *,
        command: tuple[str, ...] = ("uv", "run", "--no-sync", "pytest"),
        pass_env: tuple[str, ...] = ("VIBEY_TEST_*",),
        now: datetime = datetime(2026, 1, 1, tzinfo=UTC),
        queue_wait_seconds: int = 3600,
        requester: str = "memory@memory:0",
    ) -> None:
        self._command = command
        self._pass_env = EnvNamePatterns(pass_env)
        self._now = now
        self._queue_wait_seconds = queue_wait_seconds
        self._requester = requester
        self.built: list[TestRunRequest] = []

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
        values = tuple(sorted(self._pass_env.select(environ)))
        request = TestRunRequest(
            request_id=uuid4(),
            cwd=str(cwd),
            selection=TestSelection(self._command, tuple(argv), tuple(gates)),
            environment=TestEnvironment.from_values(
                python="memory", distributions="0" * 64, database="unset", values=values
            ),
            env=values,
            fresh=fresh,
            grant=grant,
            requested_at=self._now,
            start_by=self._now + timedelta(seconds=self._queue_wait_seconds),
            requester=self._requester,
        )
        self.built.append(request)
        return request


class ScriptedFastPath:
    def __init__(
        self, answers: Mapping[tuple[str, tuple[str, ...]], TestRunResult] | None = None
    ) -> None:
        self._answers = dict(answers or {})
        self.asked: list[TestRunRequest] = []

    async def answer(self, request: TestRunRequest) -> TestRunResult | None:
        self.asked.append(request)
        if request.fresh or request.grant or request.selection.collects_coverage:
            return None
        found = self._answers.get((request.cwd, request.selection.argv))
        return None if found is None else dataclasses.replace(found, request_id=request.request_id)
