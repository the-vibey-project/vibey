# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The harness composition over the in-memory harness fakes (implements
`HarnessCompositionInterface`). Nothing is opened, read or run."""

from pathlib import Path

from tests.fakes.harness_client import ScriptedHarnessClient
from tests.fakes.harness_fakes import (
    InMemoryMachineLock,
    InMemoryTestRunStore,
    ScriptedEnvironmentProbe,
    ScriptedTreeDigest,
)
from tests.fakes.harness_instance import ScriptedHarnessInstance
from tests.fakes.harness_requests import FixedRequestBuilder, ScriptedFastPath
from tests.fakes.observability import RecordingLogger
from tests.fakes.system import FakeClock
from vibey.domain.engine.services.test_harness_codec import TestHarnessCodec
from vibey.domain.engine.services.test_reuse_policy import TestReusePolicy
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.engine.services.test_harness_names import TestHarnessNames
from vibey.infrastructure.engine.services.test_harness_service import TestHarnessService
from vibey.infrastructure.engine.services.test_harness_settings import TestHarnessSettings
from vibey.infrastructure.engine.services.test_harness_topology import TestHarnessTopology


class InMemoryHarnessComposition:
    __test__ = False

    def __init__(
        self,
        *,
        settings: TestHarnessSettings | None = None,
        clock: FakeClock | None = None,
        store: InMemoryTestRunStore | None = None,
        lock: InMemoryMachineLock | None = None,
        instance: ScriptedHarnessInstance | None = None,
        client: ScriptedHarnessClient | None = None,
        announcement: str | None = None,
        fail_client: BaseException | None = None,
    ) -> None:
        self._settings = settings or TestHarnessSettings.from_sources(
            None,
            {"HOME": "/memory", "VIBEY_HARNESS_STATE_DIR": "/memory/test-harness"},
            hostname="memory",
        )
        self._clock = clock or FakeClock()
        self._store = store or InMemoryTestRunStore()
        self._lock = lock or InMemoryMachineLock()
        self._instance = instance or ScriptedHarnessInstance()
        self._client = client or ScriptedHarnessClient()
        self._announcement = announcement
        self._fail_client = fail_client
        self._digest = ScriptedTreeDigest()
        self._probe = ScriptedEnvironmentProbe()
        self._reuse = TestReusePolicy(self._settings.pass_ttl, self._settings.fail_ttl)
        self._builder = FixedRequestBuilder(command=self._settings.command)
        self._fast_path = ScriptedFastPath()
        self.client_calls = 0
        self.amqp = InMemoryAmqpClient()
        self.closed = False
        self._config_path: Path | None = None

    @property
    def settings(self) -> TestHarnessSettings:
        return self._settings

    @property
    def clock(self) -> FakeClock:
        return self._clock

    @property
    def config_path(self) -> Path | None:
        return self._config_path

    @property
    def requester(self) -> str:
        return "memory@memory:0"

    @property
    def announcement(self) -> str | None:
        return self._announcement

    def store(self) -> InMemoryTestRunStore:
        return self._store

    def lock(self) -> InMemoryMachineLock:
        return self._lock

    def digest(self) -> ScriptedTreeDigest:
        return self._digest

    def probe(self) -> ScriptedEnvironmentProbe:
        return self._probe

    def reuse(self) -> TestReusePolicy:
        return self._reuse

    def builder(self) -> FixedRequestBuilder:
        return self._builder

    def fast_path(self, backend: str = "local") -> ScriptedFastPath:
        return self._fast_path

    def instance(self, backend: str = "local") -> ScriptedHarnessInstance:
        return self._instance

    def names(self) -> TestHarnessNames:
        return TestHarnessNames(prefix="vibey", instance=self._settings.instance)

    def topology(self) -> TestHarnessTopology:
        return TestHarnessTopology(client=self.amqp, names=self.names(), settings=self._settings)

    def service(self) -> TestHarnessService:
        return TestHarnessService(
            client=self.amqp,
            names=self.names(),
            topology=self.topology(),
            instance=self.instance("rabbitmq"),
            codec=TestHarnessCodec(),
            store=self.store(),
            clock=self._clock,
            settings=self._settings,
            logger=RecordingLogger(),
        )

    async def aclose(self) -> None:
        self.closed = True

    async def client(self) -> ScriptedHarnessClient:
        self.client_calls += 1
        if self._fail_client is not None:
            raise self._fail_client
        return self._client
