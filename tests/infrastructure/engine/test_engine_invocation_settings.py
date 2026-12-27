# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Which way a process invokes its engines (#607)."""

import pytest

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.services.config import Config
from vibey.infrastructure.engine.models.engine_invocation_not_configured import (
    EngineInvocationNotConfigured,
)
from vibey.infrastructure.engine.models.engine_invocation_settings import (
    EngineInvocationSettings,
)

DECLARED = """
[project]
name = "x"
[engines]
invocation = "service"
[bus]
amqp_url = "amqp://c:d@file:5672/"
vhost = "work"
prefix = "team"
[loop_services]
root = "/work"
"""


def test_default_invocation_is_subprocess() -> None:
    settings = EngineInvocationSettings.from_sources(None, {})

    assert settings.mode == "subprocess"
    assert settings.amqp_url is None
    assert (settings.vhost, settings.prefix) == ("/", "vibey")
    assert settings.loop_services.for_loop(Loop.PAIDLOOP).route_wait_seconds == 30


def test_the_file_is_read_when_the_environment_is_silent() -> None:
    settings = EngineInvocationSettings.from_sources(
        Config.load_config_from_string(DECLARED), {"VIBEY_ENGINE_INVOCATION": ""}
    )

    assert settings.mode == "service"
    assert settings.amqp_url == "amqp://c:d@file:5672/"
    assert (settings.vhost, settings.prefix) == ("work", "team")
    assert settings.loop_services.root == "/work"


def test_the_environment_beats_the_file() -> None:
    settings = EngineInvocationSettings.from_sources(
        Config.load_config_from_string(DECLARED),
        {
            "VIBEY_ENGINE_INVOCATION": "subprocess",
            "VIBEY_BUS_AMQP_URL": "amqp://u:p@env:5672/",
            "VIBEY_BUS_VHOST": "other",
            "VIBEY_BUS_PREFIX": "mine",
        },
    )

    assert settings.mode == "subprocess"
    assert settings.amqp_url == "amqp://u:p@env:5672/"
    assert (settings.vhost, settings.prefix) == ("other", "mine")
    assert "u:p" not in repr(settings)


def test_an_unknown_mode_is_refused() -> None:
    with pytest.raises(ConfigError, match="VIBEY_ENGINE_INVOCATION"):
        EngineInvocationSettings.from_sources(None, {"VIBEY_ENGINE_INVOCATION": "thread"})


def test_the_refusal_names_both_remedies() -> None:
    message = str(EngineInvocationNotConfigured())

    assert "export VIBEY_BUS_AMQP_URL=amqp://USER:PASS@HOST:5672/" in message
    assert "export VIBEY_ENGINE_INVOCATION=subprocess" in message
