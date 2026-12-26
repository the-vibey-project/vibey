# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The environment an engine needs so its pytest reaches the harness (#743, ADR-0045 §10)."""

import pytest

from vibey.domain.engine.services.config import Config
from vibey.infrastructure.engine.services import harness_routing_environment as rte
from vibey.infrastructure.engine.services import test_harness_settings as hs
from vibey.infrastructure.engine.services.interfaces import (
    harness_routing_environment_interface as rtei,
)


def _environment(mode: str) -> rte.HarnessRoutingEnvironment:
    config = Config.load_config_from_string(
        f'[project]\nname = "x"\n[test_harness]\nroute_engines = "{mode}"\nengine_wait_seconds = 42'
    )
    return rte.HarnessRoutingEnvironment(
        hs.TestHarnessSettings.from_sources(config, {"HOME": "/h"}, hostname="t")
    )


@pytest.mark.parametrize(
    ("mode", "expected"),
    [
        ("off", {}),
        ("locked", {"VIBEY_HARNESS_ROUTE": "locked", "VIBEY_HARNESS_WAIT_SECONDS": "42"}),
        ("queue", {"VIBEY_HARNESS_ROUTE": "queue", "VIBEY_HARNESS_WAIT_SECONDS": "42"}),
    ],
)
def test_overlay_table(mode: str, expected: dict[str, str]) -> None:
    assert _environment(mode).overlay() == expected


def test_routing_env_satisfies_its_interface() -> None:
    assert isinstance(_environment("off"), rtei.HarnessRoutingEnvironmentInterface)
