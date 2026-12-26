# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The test harness, composed in one place (sub-doctrine 8.e, ADR-0045 section 13, issue #461).

The `local` backend only: `rabbitmq` is refused with its remedy until it is composed here."""

import getpass
import os
import sys
from collections.abc import Mapping
from pathlib import Path

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.bootstrap.engine.services.interfaces.harness_composition_interface import (
    HarnessCompositionInterface,
)
from vibey.bootstrap.engine.services.system_clock import SystemClock
from vibey.domain.engine.models.vibey_config import VibeyConfig
from vibey.domain.engine.services.test_harness_codec import TestHarnessCodec
from vibey.domain.engine.services.test_outcome_policy import TestOutcomePolicy
from vibey.domain.engine.services.test_reuse_policy import TestReusePolicy
from vibey.domain.engine.services.test_run_record_codec import TestRunRecordCodec
from vibey.infrastructure.engine.models.test_harness_not_configured import (
    TestHarnessNotConfigured,
)
from vibey.infrastructure.engine.services.coverage_data_keeper import CoverageDataKeeper
from vibey.infrastructure.engine.services.coverage_gates import CoverageGates
from vibey.infrastructure.engine.services.environment_probe import EnvironmentProbe
from vibey.infrastructure.engine.services.file_test_run_store import FileTestRunStore
from vibey.infrastructure.engine.services.harness_child_environment import HarnessChildEnvironment
from vibey.infrastructure.engine.services.harness_instance import HarnessInstance
from vibey.infrastructure.engine.services.interfaces.harness_instance_interface import (
    HarnessInstanceInterface,
)
from vibey.infrastructure.engine.services.jsonl_measurement_sink import JsonlMeasurementSink
from vibey.infrastructure.engine.services.local_harness_client import LocalHarnessClient
from vibey.infrastructure.engine.services.machine_lock import MachineLock
from vibey.infrastructure.engine.services.measuring_harness_instance import (
    MeasuringHarnessInstance,
)
from vibey.infrastructure.engine.services.process_reaper import ProcessReaper
from vibey.infrastructure.engine.services.reuse_fast_path import ReuseFastPath
from vibey.infrastructure.engine.services.supervisor_spawner import SupervisorSpawner
from vibey.infrastructure.engine.services.test_harness_request_builder import (
    TestHarnessRequestBuilder,
)
from vibey.infrastructure.engine.services.test_harness_run_executor import TestHarnessRunExecutor
from vibey.infrastructure.engine.services.test_harness_settings import TestHarnessSettings
from vibey.infrastructure.engine.services.working_tree_digest import WorkingTreeDigest


class HarnessComposition(HarnessCompositionInterface):
    """Each piece is built on first use and kept."""

    __test__ = False

    SUPERVISOR = ("-m", "vibey", "test-harness", "execute", "--request-file")

    def __init__(
        self,
        *,
        settings: TestHarnessSettings,
        environ: Mapping[str, str],
        clock: ClockInterface,
        config_path: Path | None = None,
    ) -> None:
        self._settings = settings
        self._environ = environ
        self._clock = clock
        self._config_path = config_path
        self._store: FileTestRunStore | None = None
        self._lock: MachineLock | None = None
        self._digest: WorkingTreeDigest | None = None
        self._probe: EnvironmentProbe | None = None
        self._reuse: TestReusePolicy | None = None
        self._builder: TestHarnessRequestBuilder | None = None
        self._fast_paths: dict[str, ReuseFastPath] = {}
        self._instances: dict[str, HarnessInstanceInterface] = {}
        self._client: LocalHarnessClient | None = None

    @classmethod
    def from_sources(
        cls,
        config: VibeyConfig | None,
        environ: Mapping[str, str],
        *,
        config_path: Path | None = None,
    ) -> "HarnessComposition":
        """The harness as this process's `vibey.toml` and environment declare it."""
        return cls(
            settings=TestHarnessSettings.from_sources(config, environ),
            environ=environ,
            clock=SystemClock(),
            config_path=config_path,
        )

    @property
    def settings(self) -> TestHarnessSettings:
        return self._settings

    @property
    def clock(self) -> ClockInterface:
        return self._clock

    @property
    def config_path(self) -> Path | None:
        return self._config_path

    @property
    def requester(self) -> str:
        return f"{getpass.getuser()}@{self._settings.instance}:{os.getpid()}"

    @property
    def announcement(self) -> str | None:
        return None

    def store(self) -> FileTestRunStore:
        if self._store is None:
            messages = TestHarnessCodec()
            self._store = FileTestRunStore(
                self._settings.state_dir,
                messages=messages,
                records=TestRunRecordCodec(messages),
            )
            self._store.ensure()
        return self._store

    def lock(self) -> MachineLock:
        if self._lock is None:
            self._lock = MachineLock(self._settings.lock_path)
        return self._lock

    def digest(self) -> WorkingTreeDigest:
        if self._digest is None:
            self._digest = WorkingTreeDigest(exclude=self._settings.tree_exclude)
        return self._digest

    def probe(self) -> EnvironmentProbe:
        if self._probe is None:
            self._probe = EnvironmentProbe(
                pass_env=self._settings.pass_env, database_env=self._settings.database_env
            )
        return self._probe

    def reuse(self) -> TestReusePolicy:
        if self._reuse is None:
            self._reuse = TestReusePolicy(self._settings.pass_ttl, self._settings.fail_ttl)
        return self._reuse

    def builder(self) -> TestHarnessRequestBuilder:
        if self._builder is None:
            self._builder = TestHarnessRequestBuilder(
                settings=self._settings,
                probe=self.probe(),
                clock=self._clock,
                requester=self.requester,
            )
        return self._builder

    def fast_path(self, backend: str = "local") -> ReuseFastPath:
        if backend not in self._fast_paths:
            self._fast_paths[backend] = ReuseFastPath(
                store=self.store(),
                digest=self.digest(),
                reuse=self.reuse(),
                clock=self._clock,
                backend=backend,
            )
        return self._fast_paths[backend]

    def instance(self, backend: str = "local") -> HarnessInstanceInterface:
        """The instance, its every answer measured into the state folder (8.g, #651)."""
        if backend not in self._instances:
            instance = HarnessInstance(
                settings=self._settings,
                store=self.store(),
                lock=self.lock(),
                digest=self.digest(),
                executor=TestHarnessRunExecutor(
                    reaper=ProcessReaper(), tail_bytes=self._settings.output_tail_bytes
                ),
                child_env=HarnessChildEnvironment(self._settings.base_env),
                gates=CoverageGates(coverage_command=self._settings.coverage_command),
                keeper=CoverageDataKeeper(),
                reuse=self.reuse(),
                outcomes=TestOutcomePolicy(),
                clock=self._clock,
                instance_environ=self._environ,
                backend=backend,
                pid=os.getpid(),
            )
            self._instances[backend] = MeasuringHarnessInstance(
                instance,
                store=self.store(),
                measurements=JsonlMeasurementSink(self._settings.state_dir / "measurements.jsonl"),
                clock=self._clock,
            )
        return self._instances[backend]

    async def client(self) -> LocalHarnessClient:
        if self._settings.backend == "rabbitmq":
            raise TestHarnessNotConfigured(
                "the rabbitmq test-harness backend is not available in this build; "
                "export VIBEY_HARNESS_BACKEND=local"
            )
        if self._client is None:
            self._client = LocalHarnessClient(
                settings=self._settings,
                store=self.store(),
                builder=self.builder(),
                fast_path=self.fast_path("local"),
                spawner=SupervisorSpawner(argv_prefix=(sys.executable, *self.SUPERVISOR)),
                lock=self.lock(),
                environ=self._environ,
                config_path=self._config_path,
            )
        return self._client
