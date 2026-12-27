# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`[engines] invocation = "service"` in the composition root (vibey#607): one loop client of its
own, one bus adapter per pool engine, and the loop-backed provider."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import pytest

from tests.fakes.app import InMemoryResourcesFactory
from vibey.application.engine.services.selecting_loop_provider import SelectingLoopProvider
from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.bootstrap.engine.services.service_mode_composition import ServiceModeComposition
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.isolation_level import IsolationLevel
from vibey.domain.engine.services.run_profile_digest import RunProfileDigest
from vibey.infrastructure.bootstrap.models.amqp_settings import AmqpSettings
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.engine.models.engine_invocation_not_configured import (
    EngineInvocationNotConfigured,
)
from vibey.infrastructure.engine.services.scripted_design_provider import ScriptedDesignProvider
from vibey.infrastructure.engine.services.scripted_visual_provider import ScriptedVisualProvider
from vibey.infrastructure.engine.services.scripted_work_plan_producer import (
    ScriptedWorkPlanProducer,
)
from vibey.infrastructure.engine.services.service_engine_adapter import ServiceEngineAdapter

URL = "amqp://u:p@h:5672/"
POOL = {EngineId.CLAUDELOOP: None, EngineId.CODEXLOOP: None}


@pytest.fixture(autouse=True)
def _a_home_of_its_own(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.delenv("VIBEY_BUS_AMQP_URL", raising=False)
    monkeypatch.delenv("VIBEY_ENGINE_INVOCATION", raising=False)


class Brokers:
    """The `loop_amqp_factory` seam: keeps every client it built."""

    def __init__(self) -> None:
        self.built: list[tuple[AmqpSettings, InMemoryAmqpClient]] = []

    def __call__(self, settings: AmqpSettings) -> InMemoryAmqpClient:
        client = InMemoryAmqpClient()
        self.built.append((settings, client))
        return client


@asynccontextmanager
async def app(brokers: Brokers) -> AsyncIterator[AppResources]:
    async with BootstrapSupport.build_app(
        url="memory://",
        resources_factory=InMemoryResourcesFactory(),
        loop_amqp_factory=brokers,
    ) as resources:
        yield resources


async def worker(resources: AppResources, root: Path, config: dict[str, Any]) -> Any:
    project = await resources.projects.create("demo", root, max_cycles=3, config=config)
    return BootstrapSupport.build_full_worker(
        resources=resources,
        project=project,
        design_provider=ScriptedDesignProvider(),
        visual_provider=ScriptedVisualProvider(),
        decomposer=ScriptedWorkPlanProducer(),
        owner="w1",
        engine_adapters={},
    )


async def test_subprocess_mode_opens_no_loop_client_and_keeps_the_adapters(
    tmp_path: Path,
) -> None:
    brokers = Brokers()
    async with app(brokers) as resources:
        assert resources.loop_client is None
        assert resources.engine_invocation.mode == "subprocess"
        assert BootstrapSupport.service_mode(resources, owner="w1") is None
        given: Any = dict(POOL)
        assert BootstrapSupport.worker_engine_adapters(resources, given, owner="w1") is given
    assert brokers.built == []


async def test_service_without_a_url_names_both_remedies(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("VIBEY_ENGINE_INVOCATION", "service")
    brokers = Brokers()
    async with app(brokers) as resources:
        with pytest.raises(EngineInvocationNotConfigured) as raised:
            await worker(resources, tmp_path, {})
    assert "export VIBEY_BUS_AMQP_URL=amqp://USER:PASS@HOST:5672/" in str(raised.value)
    assert "export VIBEY_ENGINE_INVOCATION=subprocess" in str(raised.value)
    assert brokers.built == []


async def test_service_mode_composes_the_loop_backed_worker_over_one_client(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("VIBEY_ENGINE_INVOCATION", "service")
    monkeypatch.setenv("VIBEY_BUS_AMQP_URL", URL)
    brokers = Brokers()
    async with app(brokers) as resources:
        client = resources.loop_client
        assert client is not None
        given: Any = dict(POOL)
        adapters = BootstrapSupport.worker_engine_adapters(resources, given, owner="w1")
        assert set(adapters) == set(POOL)
        assert all(isinstance(a, ServiceEngineAdapter) for a in adapters.values())
        service = BootstrapSupport.service_mode(resources, owner="w1")
        assert service is not None
        provider = service.provider(
            resources, adapters=adapters, owner="w1", allow_list=None, local_engines=()
        )
        assert isinstance(provider, SelectingLoopProvider)
        assert provider.pool == frozenset(POOL)
        composed = ServiceModeComposition.provider
        seen: list[dict[str, Any]] = []

        def spy(self: ServiceModeComposition, *args: Any, **kwargs: Any) -> Any:
            seen.append(kwargs)
            return composed(self, *args, **kwargs)

        monkeypatch.setattr(ServiceModeComposition, "provider", spy)
        assert await worker(resources, tmp_path, {}) is not None
        [given_to_the_provider] = seen
        # The service-mode worker honours what the in-process one does (ADR-0070, ADR-0079).
        for feature in ("dispatch", "failover", "failover_prober"):
            assert given_to_the_provider[feature] is not None, feature
        assert resources.loop_client is client
    [(settings, _)] = brokers.built
    assert settings.url == URL


@pytest.mark.parametrize(
    ("config", "named"),
    [
        (
            {"isolation": {"level": "container", "image": "a:1", "gate_image": "b:1"}},
            "isolation.level = container",
        ),
        ({"engine_environment": {}}, "engine_environment"),
    ],
)
async def test_service_mode_refuses_what_a_run_request_cannot_carry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, config: dict[str, Any], named: str
) -> None:
    monkeypatch.setenv("VIBEY_ENGINE_INVOCATION", "service")
    monkeypatch.setenv("VIBEY_BUS_AMQP_URL", URL)
    async with app(Brokers()) as resources:
        with pytest.raises(ValueError, match=named):
            await worker(resources, tmp_path, config)


async def test_a_loop_profile_carries_the_projects_protections(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("VIBEY_ENGINE_INVOCATION", "service")
    monkeypatch.setenv("VIBEY_BUS_AMQP_URL", URL)
    isolation = {"level": "container", "image": "a:1", "gate_image": "b:1"}
    async with app(Brokers()) as resources:
        service = BootstrapSupport.service_mode(resources, owner="w1")
        assert service is not None
        boxed = {"loop_profile": {"name": "boxed"}, "isolation": isolation}

        level, profile = service.declared(boxed)

        assert level is IsolationLevel.CONTAINER
        assert profile is not None and profile.name == "boxed"
        assert profile.digest == RunProfileDigest().digest(isolation, None)
        adapters = service.adapters(frozenset(POOL), boxed)
        assert all(isinstance(a, ServiceEngineAdapter) for a in adapters.values())
        built: dict[str, Any] = {
            "cwd": tmp_path,
            "max_turns": 1,
            "max_dollars": 1.0,
            "spend_recorder": None,
        }
        _, given = service.claude_process(boxed, **built)
        assert given is IsolationLevel.CONTAINER
        vm = {"loop_profile": {"name": "vm"}, "engine_environment": {}}
        assert service.claude_process(vm, **built)[1] is IsolationLevel.WORKTREE
        with pytest.raises(ValueError, match="engine_environment"):
            service.declared({"loop_profile": {"name": "a"}, "engine_environment": {"nope": 1}})
