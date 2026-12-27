# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The static pool of service-mode adapters (ADR-0046 §10)."""

from datetime import UTC, datetime
from pathlib import Path

from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.services.loop_config import LoopConfig
from vibey.domain.engine.services.loop_services_config import LoopServicesConfig
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.in_memory_loop_client import InMemoryLoopClient
from vibey.infrastructure.engine.services.interfaces.service_adapter_factory_interface import (
    ServiceAdapterFactoryInterface,
)
from vibey.infrastructure.engine.services.service_adapter_factory import ServiceAdapterFactory

PAID = EngineId.CLAUDELOOP
SOVEREIGN = EngineId.GPTOSSLOOP
CONFIG = LoopServicesConfig(sovereignloop=LoopConfig(default_model="gpt-oss:20b"))


class Clock:
    def now(self) -> datetime:
        return datetime(2026, 12, 26, 12, tzinfo=UTC)


def factory(tmp_path: Path, client: InMemoryLoopClient) -> ServiceAdapterFactory:
    return ServiceAdapterFactory(
        client=client,
        config=CONFIG,
        clock=Clock(),
        descriptors=ClaudeloopLocalDescriptors.by_engine_id(),
        caller="w1",
        probe_cwd=tmp_path,
    )


async def test_one_adapter_per_pool_engine_over_one_client(tmp_path: Path) -> None:
    client = InMemoryLoopClient(clock=Clock())
    built = factory(tmp_path, client)

    adapters = built.build(frozenset({PAID, SOVEREIGN}))
    for adapter in adapters.values():
        await adapter.preflight()

    assert set(adapters) == {PAID, SOVEREIGN}
    assert {r.engine_id: r.model_pin for r in client.submitted} == {
        PAID.value: None,
        SOVEREIGN.value: "gpt-oss:20b",
    }
    assert isinstance(built, ServiceAdapterFactoryInterface)


def test_an_engine_with_no_descriptor_is_skipped(tmp_path: Path) -> None:
    bare = ServiceAdapterFactory(
        client=InMemoryLoopClient(clock=Clock()),
        config=CONFIG,
        clock=Clock(),
        descriptors={},
        caller="w1",
        probe_cwd=tmp_path,
    )

    assert bare.build(frozenset({PAID})) == {}
