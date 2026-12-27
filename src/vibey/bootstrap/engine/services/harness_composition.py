# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The test harness, composed in one place (sub-doctrine 8.e, ADR-0045 section 13, issues #461
and #741).

`auto` uses the machine's queue only when a service consumes it, and otherwise takes the machine
lock and says so."""

import getpass
import os
import sys
from collections.abc import Callable, Mapping
from pathlib import Path

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.bootstrap.engine.services.interfaces.harness_composition_interface import (
    HarnessCompositionInterface,
)
from vibey.bootstrap.engine.services.system_clock import SystemClock
from vibey.domain.engine.models.bus_config import BusConfig
from vibey.domain.engine.models.vibey_config import VibeyConfig
from vibey.domain.engine.services.test_harness_codec import TestHarnessCodec
from vibey.domain.engine.services.test_outcome_policy import TestOutcomePolicy
from vibey.domain.engine.services.test_reuse_policy import TestReusePolicy
from vibey.domain.engine.services.test_run_record_codec import TestRunRecordCodec
from vibey.infrastructure.bootstrap.models.amqp_settings import AmqpSettings
from vibey.infrastructure.bootstrap.services.amqp_client import AmqpClient
from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
    AmqpClientInterface,
)
from vibey.infrastructure.engine.models.test_harness_not_configured import (
    TestHarnessNotConfigured,
)
from vibey.infrastructure.engine.services.amqp_harness_client import AmqpHarnessClient
from vibey.infrastructure.engine.services.coverage_data_keeper import CoverageDataKeeper
from vibey.infrastructure.engine.services.coverage_gates import CoverageGates
from vibey.infrastructure.engine.services.environment_probe import EnvironmentProbe
from vibey.infrastructure.engine.services.file_test_run_store import FileTestRunStore
from vibey.infrastructure.engine.services.harness_child_environment import HarnessChildEnvironment
from vibey.infrastructure.engine.services.harness_instance import HarnessInstance
from vibey.infrastructure.engine.services.interfaces.harness_client_interface import (
    HarnessClientInterface,
)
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
from vibey.infrastructure.engine.services.structlog_app_logger import StructlogAppLogger
from vibey.infrastructure.engine.services.supervisor_spawner import SupervisorSpawner
from vibey.infrastructure.engine.services.test_harness_backend_resolver import (
    TestHarnessBackendResolver,
)
from vibey.infrastructure.engine.services.test_harness_names import TestHarnessNames
from vibey.infrastructure.engine.services.test_harness_request_builder import (
    TestHarnessRequestBuilder,
)
from vibey.infrastructure.engine.services.test_harness_run_executor import TestHarnessRunExecutor
from vibey.infrastructure.engine.services.test_harness_service import TestHarnessService
from vibey.infrastructure.engine.services.test_harness_settings import TestHarnessSettings
from vibey.infrastructure.engine.services.test_harness_topology import TestHarnessTopology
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
        config: VibeyConfig | None = None,
        amqp_factory: Callable[[str], AmqpClientInterface] | None = None,
    ) -> None:
        bus = BusConfig() if config is None else config.bus
        # The environment wins over the file, as it does wherever the bus is resolved.
        self._amqp_url = environ.get("VIBEY_BUS_AMQP_URL") or bus.amqp_url
        self._prefix = environ.get("VIBEY_BUS_PREFIX") or bus.prefix
        self._amqp_factory = amqp_factory or (
            lambda url: AmqpClient(AmqpSettings(url=url, connection_name="vibey.tests"))
        )
        self._amqp: AmqpClientInterface | None = None
        self._queue_client: AmqpHarnessClient | None = None
        self._announcement: str | None = None
        self._chosen: HarnessClientInterface | None = None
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
            config=config,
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
        return self._announcement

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

    def names(self) -> TestHarnessNames:
        return TestHarnessNames(prefix=self._prefix, instance=self._settings.instance)

    def topology(self) -> TestHarnessTopology:
        return TestHarnessTopology(
            client=self._broker(), names=self.names(), settings=self._settings
        )

    async def client(self) -> HarnessClientInterface:
        if self._chosen is None:
            backend, self._announcement = await TestHarnessBackendResolver().resolve(
                backend=self._settings.backend,
                amqp_url=self._amqp_url,
                probe=lambda: self._queued().unavailable_reason(),
            )
            self._chosen = self._queued() if backend == "rabbitmq" else self._local()
        return self._chosen

    def service(self) -> TestHarnessService:
        return TestHarnessService(
            client=self._broker(),
            names=self.names(),
            topology=self.topology(),
            instance=self.instance("rabbitmq"),
            codec=TestHarnessCodec(),
            store=self.store(),
            clock=self._clock,
            settings=self._settings,
            logger=StructlogAppLogger(component="test-harness"),
        )

    async def aclose(self) -> None:
        """Close the reply consumer and the broker connection, when either was opened."""
        if self._queue_client is not None:
            await self._queue_client.close()
            self._queue_client = None
        if self._amqp is not None:
            await self._amqp.close()
            self._amqp = None
        self._chosen = None

    def _broker(self) -> AmqpClientInterface:
        if self._amqp is None:
            if not (self._amqp_url and self._amqp_url.strip()):
                raise TestHarnessNotConfigured(TestHarnessBackendResolver.NOT_CONFIGURED)
            self._amqp = self._amqp_factory(self._amqp_url)
        return self._amqp

    def _queued(self) -> AmqpHarnessClient:
        if self._queue_client is None:
            self._queue_client = AmqpHarnessClient(
                client=self._broker(),
                names=self.names(),
                codec=TestHarnessCodec(),
                builder=self.builder(),
                fast_path=self.fast_path("rabbitmq"),
                settings=self._settings,
            )
        return self._queue_client

    def _local(self) -> LocalHarnessClient:
        return LocalHarnessClient(
            settings=self._settings,
            store=self.store(),
            builder=self.builder(),
            fast_path=self.fast_path("local"),
            spawner=SupervisorSpawner(argv_prefix=(sys.executable, *self.SUPERVISOR)),
            lock=self.lock(),
            environ=self._environ,
            config_path=self._config_path,
        )
