# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The routing overlay under each subprocess adapter's own overlay (#744, ADR-0045 §10)."""

import pytest

from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.services.config import Config
from vibey.infrastructure.engine.services.child_environment import ChildEnvironment
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.harness_routing_environment import (
    HarnessRoutingEnvironment,
)
from vibey.infrastructure.engine.services.local_engine_settings import LocalEngineSettings
from vibey.infrastructure.engine.services.loop_process_adapter import LoopProcessAdapter
from vibey.infrastructure.engine.services.test_harness_settings import TestHarnessSettings

ROUTING = HarnessRoutingEnvironment(
    TestHarnessSettings.from_sources(
        Config.load_config_from_string(
            '[project]\nname = "x"\n[test_harness]\nroute_engines = "queue"'
        ),
        {"HOME": "/h"},
        hostname="t",
    )
).overlay()


class Endpoint:
    def __init__(self, overlay: dict[str, str]) -> None:
        self._overlay = overlay

    def overlay_for(self, engine_id: EngineId) -> dict[str, str]:
        return dict(self._overlay)

    def model_for(self, engine_id: EngineId) -> str | None:
        return None


def _local(overlay: dict[str, str], routing: dict[str, str] | None = None) -> LoopProcessAdapter:
    settings = LocalEngineSettings(environ={}, config={}, routing_overlay=routing)
    adapter = settings.adapter(EngineId.GPTOSSLOOP, Endpoint(overlay))
    assert isinstance(adapter, LoopProcessAdapter)
    return adapter


def test_a_paid_engine_carries_the_route() -> None:
    adapter = LoopProcessAdapter(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, routing_overlay=ROUTING
    )
    env = adapter._engine_environment()
    assert env["VIBEY_HARNESS_ROUTE"] == "queue"
    assert env["VIBEY_HARNESS_WAIT_SECONDS"] == "110"


def test_a_local_engine_carries_the_route_beside_its_own_overlay() -> None:
    env = _local({"X_ENDPOINT": "http://127.0.0.1:11434"}, ROUTING)._engine_environment()
    assert env["VIBEY_HARNESS_ROUTE"] == "queue"
    assert env["VIBEY_HARNESS_WAIT_SECONDS"] == "110"
    assert env["X_ENDPOINT"] == "http://127.0.0.1:11434"


def test_routing_overlay_sits_under_the_engine_overlay() -> None:
    env = _local({"VIBEY_HARNESS_ROUTE": "locked"}, ROUTING)._engine_environment()
    assert env["VIBEY_HARNESS_ROUTE"] == "locked"


def test_no_routing_overlay_changes_nothing() -> None:
    plain = LoopProcessAdapter(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, env_overlay={"X_A": "1"}
    )
    local = _local({"X_A": "1"})
    assert plain.routing_overlay == {} and local.routing_overlay == {}
    assert local.env_overlay == {"X_A": "1"}
    assert not any(name.startswith("VIBEY_") for name in plain._engine_environment())


@pytest.mark.parametrize("name", ["VIBEY_HARNESS_ROUTE", "VIBEY_HARNESS_WAIT_SECONDS"])
def test_only_vibeys_overlay_may_set_the_route_and_no_allow_list_admits_it(name: str) -> None:
    session = ChildEnvironment.model_session_forbidden()
    assert session.forbids(name) and session.grants_overlay(name)
    assert not ChildEnvironment.gate_forbidden().grants_overlay(name)


def test_the_routing_overlay_cannot_smuggle_in_a_forbidden_variable() -> None:
    with pytest.raises(ValueError, match="can never be passed to a child process"):
        LoopProcessAdapter(
            descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP,
            routing_overlay={"VIBEY_PG_URL": "postgresql://x"},
        )
