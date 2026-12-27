# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The free path is the whole tool (#834).

Bill of Rights IV: "Every engineer receives the whole tool — free, at full strength,
forever." This test must never be weakened to make a paid feature pass.

Sub-doctrine 8.b names one declared exception to sovereign-first: the engine surface
defaults to `paidloop` through `claudeloop` (ADR-0107). So "the free configuration" here is
the sovereign opt-in -- the `gptossloop` switch on and the pool declared as `gptossloop` --
and the exception is pinned to exactly that one engine, so that a second paid default fails.
No paid credential is needed by anything asserted below.

Module-level test functions rather than a class with an interface beside it (ADR-0016),
for the reason tests/meta/test_tools_matrix_covers_every_package.py gives: pytest collects
`test_*` functions, and the rule is about production code.
"""

from __future__ import annotations

from collections.abc import Iterator

import typer
from typer.testing import CliRunner

from vibey.cli.engine.controllers.main import Main
from vibey.domain.engine.models.capability import Capability
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.engine_tier import EngineTier
from vibey.domain.engine.services.config import Config
from vibey.domain.engine.services.failover import Failover
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.local_engine_settings import LocalEngineSettings

# The one paid engine a configuration may run without declaring it (8.b, ADR-0107).
DECLARED_EXCEPTION = (EngineId.CLAUDELOOP,)

PROJECT: dict[str, object] = {"name": "free"}

FREE_TOML: dict[str, object] = {
    "project": PROJECT,
    "features": {"gptossloop": True},
    "engines": {"enabled": [EngineId.GPTOSSLOOP.value]},
}

# What the paid default engine claims and the sovereign one does not yet. It may only shrink.
KNOWN_CAPABILITY_GAP = frozenset({Capability.ATTACHMENTS, Capability.WEB_SEARCH})

BY_ID = ClaudeloopLocalDescriptors.by_engine_id()
PAID_ENV = sorted(
    {
        name
        for descriptor in ClaudeloopLocalDescriptors.all_descriptors()
        if descriptor.tier is EngineTier.PAID
        for name in descriptor.auth_env
    }
)


def _paid(engines: tuple[str, ...]) -> tuple[EngineId, ...]:
    return tuple(EngineId(e) for e in engines if BY_ID[EngineId(e)].tier is EngineTier.PAID)


def _command_paths(app: typer.Typer, prefix: tuple[str, ...] = ()) -> Iterator[tuple[str, ...]]:
    for command in app.registered_commands:
        assert command.callback is not None
        name = command.name or command.callback.__name__.replace("_", "-")
        yield (*prefix, name)
    for group in app.registered_groups:
        assert group.typer_instance is not None
        assert isinstance(group.name, str)
        yield from _command_paths(group.typer_instance, (*prefix, group.name))


def test_the_only_paid_engine_on_without_a_declaration_is_the_declared_exception() -> None:
    assert _paid(Config.parse_config({"project": PROJECT}).engines.enabled) == DECLARED_EXCEPTION


def test_the_free_configuration_runs_sovereign_engines_only() -> None:
    enabled = Config.parse_config(FREE_TOML).engines.enabled

    assert enabled == (EngineId.GPTOSSLOOP.value,)
    assert _paid(enabled) == ()


def test_one_switch_brings_the_sovereign_engine_with_no_environment() -> None:
    settings = LocalEngineSettings(environ={}, config={"features": {"gptossloop": True}})

    assert settings.enabled_engines == (EngineId.GPTOSSLOOP,)
    assert BY_ID[EngineId.GPTOSSLOOP].tier is EngineTier.LOCAL
    assert BY_ID[EngineId.GPTOSSLOOP].auth_env == ()


def test_the_default_failover_target_is_sovereign() -> None:
    assert BY_ID[EngineId(Failover.DEFAULT_TARGET_ENGINE)].tier is EngineTier.LOCAL


def test_design_and_decompose_reach_the_sovereign_provider_by_name() -> None:
    provider = Main._resolve_provider(EngineId.GPTOSSLOOP.value)

    assert BY_ID[EngineId(provider)].tier is EngineTier.LOCAL


def test_an_unnamed_provider_is_the_declared_exception_and_no_other() -> None:
    assert (EngineId(Main._resolve_provider(None)),) == DECLARED_EXCEPTION


def test_the_sovereign_engine_lacks_no_capability_beyond_the_known_gap() -> None:
    paid_default = BY_ID[DECLARED_EXCEPTION[0]].capabilities

    missing = paid_default - BY_ID[EngineId.GPTOSSLOOP].capabilities

    assert missing <= KNOWN_CAPABILITY_GAP


def test_the_default_cloud_is_the_sovereign_one() -> None:
    assert Config.parse_config({"project": PROJECT}).deploy.target == "openstack"
    assert Config.parse_config(FREE_TOML).deploy.target == "openstack"


def test_every_command_is_present_and_answers_without_paid_credentials() -> None:
    assert PAID_ENV, "no paid descriptor names a credential, so this would prove nothing"
    runner = CliRunner()
    environment: dict[str, str | None] = dict.fromkeys(PAID_ENV)
    paths = list(_command_paths(Main.app))

    refused = [
        " ".join(path)
        for path in paths
        if runner.invoke(Main.app, [*path, "--help"], env=environment).exit_code != 0
    ]

    assert refused == []
    assert len(paths) >= 22
