# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""claudeloop-local is a paidloop adapter, declared-only (ADR-0137, sub-doctrine 8.b)."""

import logging

import pytest

from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.engine_tier import EngineTier
from vibey.domain.engine.services.config import Config
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.local_endpoint_environment import LocalEndpointEnvironment
from vibey.infrastructure.engine.services.local_engine_settings import LocalEngineSettings
from vibey.infrastructure.engine.services.local_engines import LocalEngines

DECLARED = {"engines": {"enabled": ["claudeloop-local"]}}


def _enabled(config: dict[str, object]) -> bool:
    return LocalEngineSettings(environ={}, config=config).enabled(EngineId.CLAUDELOOP_LOCAL)


def test_claudeloop_local_is_a_paid_adapter() -> None:
    settings = LocalEngineSettings(
        environ={}, config={"engines": {"claudeloop_local": {"profile": "gpu"}}}
    )
    built = settings.descriptor(EngineId.CLAUDELOOP_LOCAL)

    assert ClaudeloopLocalDescriptors().build().tier is EngineTier.PAID
    assert built.tier is EngineTier.PAID
    assert built.doctor_args == ("--profile", "gpu")


def test_the_sovereign_descriptors_hold_only_the_local_tier() -> None:
    local = ClaudeloopLocalDescriptors.local_descriptors()

    assert [d.engine_id for d in local] == [EngineId.GPTOSSLOOP, EngineId.QWENLOOP]
    assert {d.tier for d in local} == {EngineTier.LOCAL}
    assert list(ClaudeloopLocalDescriptors.by_engine_id())[-1] is EngineId.CLAUDELOOP_LOCAL


def test_there_is_no_claudeloop_local_switch() -> None:
    assert "claudeloop-local" not in Config.LOCAL_ENGINE_FEATURES
    assert EngineId.CLAUDELOOP_LOCAL not in {
        s.engine_id for s in LocalEngines.LOCAL_ENGINE_SWITCHES
    }


@pytest.mark.parametrize("config", [DECLARED, {"engines": ["claudeloop", "claudeloop-local"]}])
def test_the_project_declares_it(config: dict[str, object]) -> None:
    assert _enabled(config) is True


@pytest.mark.parametrize(
    "config",
    [
        {},
        {"engines": {"enabled": "claudeloop-local"}},
        {"engines": "claudeloop-local"},
        {"engines": {}},
        {"engines": {"enabled": ["claudeloop"]}},
    ],
)
def test_other_shapes_declare_nothing(config: dict[str, object]) -> None:
    assert _enabled(config) is False


@pytest.mark.parametrize(
    ("environ", "config"),
    [
        ({"VIBEY_FEATURE_CLAUDELOOP_LOCAL": "1"}, {}),
        ({}, {"features": {"claudeloop_local": True}}),
    ],
)
def test_the_old_switch_is_ignored_and_said_so_once(
    environ: dict[str, str], config: dict[str, object], caplog: pytest.LogCaptureFixture
) -> None:
    settings = LocalEngineSettings(environ=environ, config=config)

    with caplog.at_level(logging.WARNING):
        assert settings.enabled(EngineId.CLAUDELOOP_LOCAL) is False
        assert settings.enabled(EngineId.CLAUDELOOP_LOCAL) is False
        assert EngineId.CLAUDELOOP_LOCAL not in settings.enabled_engines

    messages = [record.getMessage() for record in caplog.records]
    assert messages == [LocalEngines.CLAUDELOOP_LOCAL_SWITCH_IGNORED]


def test_no_warning_without_the_old_switch(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.WARNING):
        assert _enabled({"features": {"gptossloop": True}}) is False

    assert caplog.records == []


def test_a_declared_claudeloop_local_joins_the_pool_with_its_profile_adapter() -> None:
    settings = LocalEngineSettings(
        environ={"VIBEY_FEATURE_GPTOSSLOOP": "1"},
        config={
            "engines": {
                "enabled": ["claudeloop-local"],
                "claudeloop_local": {"profile": "gpu"},
            }
        },
    )

    assert settings.enabled_engines == (EngineId.GPTOSSLOOP, EngineId.CLAUDELOOP_LOCAL)
    adapter = settings.adapters(LocalEndpointEnvironment({}))[EngineId.CLAUDELOOP_LOCAL]
    assert adapter.descriptor.tier is EngineTier.PAID
    assert adapter.descriptor.doctor_args == ("--profile", "gpu")


@pytest.mark.parametrize(
    ("tables", "enabled", "build"),
    [
        ('[engines]\nenabled = ["claudeloop-local"]\n', ("claudeloop-local",), None),
        (
            '[phases.build]\nengines = ["claudeloop-local"]\n',
            Config.DEFAULT_ENGINES,
            ("claudeloop-local",),
        ),
    ],
)
def test_config_takes_claudeloop_local_without_any_feature(
    tables: str, enabled: tuple[str, ...], build: tuple[str, ...] | None
) -> None:
    config = Config.load_config_from_string(f'[project]\nname = "x"\n\n{tables}')

    assert config.features.claudeloop_local is False
    assert config.engines.enabled == enabled
    assert config.phases.build.engines == build


def test_the_legacy_feature_key_still_parses_and_joins_nothing() -> None:
    config = Config.load_config_from_string(
        '[project]\nname = "x"\n\n[features]\nclaudeloop_local = true\n'
    )

    assert config.features.claudeloop_local is True
    assert "claudeloop-local" not in config.engines.enabled
