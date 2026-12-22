# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`[loop_services]`: the two loops' settings (#567, sub-doctrine 8.c)."""

from typing import Any

import pytest

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.seat_config import SeatConfig
from vibey.domain.engine.services.config import Config
from vibey.domain.engine.services.interfaces.loop_config_interface import LoopConfigInterface
from vibey.domain.engine.services.interfaces.loop_services_config_interface import (
    LoopServicesConfigInterface,
)
from vibey.domain.engine.services.interfaces.loop_services_config_parser_interface import (
    LoopServicesConfigParserInterface,
)
from vibey.domain.engine.services.loop_config import LoopConfig
from vibey.domain.engine.services.loop_services_config import LoopServicesConfig
from vibey.domain.engine.services.loop_services_config_parser import LoopServicesConfigParser
from vibey.domain.engine.services.sovereign_model import SovereignModel
from vibey.infrastructure.engine.services.config_loader import ConfigLoader
from vibey.infrastructure.engine.services.ollama_chat import OllamaChat

SOVEREIGN = Loop.SOVEREIGNLOOP
PAID = Loop.PAIDLOOP


def _parse(table: Any) -> LoopServicesConfig:
    return LoopServicesConfigParser().parse({"loop_services": table})


def _refused(table: Any, path: str, message: str) -> None:
    with pytest.raises(ConfigError) as caught:
        _parse(table)
    assert (caught.value.path, caught.value.message) == (path, message)


def test_defaults() -> None:
    parsed = Config.parse_config({"project": {"name": "x"}}).loop_services

    assert parsed == LoopServicesConfig() == LoopServicesConfigParser().parse({})
    assert (parsed.root, parsed.state_dir) == ("/", "")
    assert parsed.sovereignloop.effective_models(SOVEREIGN) == (
        SovereignModel.default_sovereign_tag(),
    )
    assert parsed.paidloop.effective_models(PAID) == ("claudeloop",)
    assert parsed.sovereignloop == LoopConfig(
        default_model=SovereignModel.default_sovereign_tag(),
        capacity=1,
        router_prefetch=16,
        delivery_limit=3,
        consumer_timeout_seconds=21_600,
        residency_max_wait_seconds=900.0,
        residency_min_hold_runs=1,
        unload_on_switch=True,
        schedule_interval_seconds=5.0,
        route_wait_seconds=30,
        run_queue_wait_seconds=3_600,
        run_deadline_seconds=21_600,
        supersede_grace_seconds=30,
        stale_lock_seconds=300,
        probe_timeout_seconds=10,
        doctor_probe_timeout_seconds=120,
        publish_progress=True,
    )


def test_paths_are_absolute() -> None:
    parsed = _parse({"root": "/work", "state_dir": "/state"})

    assert (parsed.root, parsed.state_dir) == ("/work", "/state")
    _refused({"root": "work"}, "loop_services.root", "must be an absolute path")
    _refused({"root": ""}, "loop_services.root", "must be an absolute path")
    _refused({"root": 1}, "loop_services.root", "must be a string")
    _refused({"state_dir": "s"}, "loop_services.state_dir", "must be empty or an absolute path")
    _refused({"state_dir": 1}, "loop_services.state_dir", "must be a string")


@pytest.mark.parametrize(
    ("table", "path"),
    [
        ({"replicas": 2, "other": 1}, "loop_services.replicas"),
        ({"sovereignloop": {"replicas": 2}}, "loop_services.sovereignloop.replicas"),
        (
            {"paidloop": {"seats": {"claudeloop": {"replicas": 2}}}},
            "loop_services.paidloop.seats.claudeloop.replicas",
        ),
    ],
)
def test_replicas_is_refused_at_every_level(table: dict[str, Any], path: str) -> None:
    _refused(table, path, LoopServicesConfigParser.REPLICAS_REFUSED)


def test_there_are_exactly_two_loops_and_every_table_is_a_table() -> None:
    _refused({"opencode": {}}, "loop_services", LoopServicesConfigParser.TWO_LOOPS)
    _refused(1, "loop_services", "must be a table")
    _refused({"paidloop": 1}, "loop_services.paidloop", "must be a table")
    _refused({"paidloop": {"colour": 1}}, "loop_services.paidloop.colour", "unknown key 'colour'")


@pytest.mark.parametrize("key", sorted(LoopServicesConfigParser.INTEGER_KEYS))
def test_integer_keys_are_bounded(key: str) -> None:
    low, high = LoopServicesConfigParser.INTEGER_KEYS[key]
    path = f"loop_services.sovereignloop.{key}"
    bound = f"of at least {low}" if high is None else f"from {low} to {high}"

    assert getattr(_parse({"sovereignloop": {key: low}}).sovereignloop, key) == low
    _refused({"sovereignloop": {key: low - 1}}, path, f"must be an integer {bound}")
    if high is not None:
        _refused({"sovereignloop": {key: high + 1}}, path, f"must be an integer {bound}")
    for wrong in (True, "1"):
        _refused({"sovereignloop": {key: wrong}}, path, "must be an integer")


def test_number_and_boolean_keys_are_checked() -> None:
    loop = _parse(
        {
            "paidloop": {
                "residency_max_wait_seconds": 0,
                "schedule_interval_seconds": 2,
                "unload_on_switch": False,
                "publish_progress": False,
            }
        }
    ).paidloop

    assert (loop.residency_max_wait_seconds, loop.schedule_interval_seconds) == (0.0, 2.0)
    assert (loop.unload_on_switch, loop.publish_progress) == (False, False)
    path = "loop_services.paidloop"
    _refused(
        {"paidloop": {"residency_max_wait_seconds": -1}},
        f"{path}.residency_max_wait_seconds",
        "must be a number of at least 0",
    )
    _refused(
        {"paidloop": {"schedule_interval_seconds": 0}},
        f"{path}.schedule_interval_seconds",
        "must be a number greater than 0",
    )
    _refused(
        {"paidloop": {"schedule_interval_seconds": True}},
        f"{path}.schedule_interval_seconds",
        "must be a number",
    )
    _refused(
        {"paidloop": {"publish_progress": 1}}, f"{path}.publish_progress", "must be true or false"
    )


def test_sovereign_models_are_named_once_and_the_default_is_one_of_them() -> None:
    loop = _parse(
        {"sovereignloop": {"models": ["a:1", "b:2"], "default_model": "b:2"}}
    ).sovereignloop

    assert loop.effective_models(SOVEREIGN) == ("a:1", "b:2")
    models = "loop_services.sovereignloop.models"
    default = "loop_services.sovereignloop.default_model"
    for wrong in ("a", [1], [" "]):
        _refused(
            {"sovereignloop": {"models": wrong}}, models, "must be a list of non-empty strings"
        )
    for wrong in (["gpt-oss:20b", "gpt-oss-20b"], ["probe"]):
        with pytest.raises(ConfigError) as caught:
            _parse({"sovereignloop": {"models": wrong}})
        assert caught.value.path == models
    _refused(
        {"sovereignloop": {"models": ["a:1"]}},
        default,
        f"{SovereignModel.default_sovereign_tag()} is not one of models",
    )
    _refused({"sovereignloop": {"default_model": ""}}, default, "must be a model name")
    with pytest.raises(ConfigError, match="reserved"):
        _parse({"sovereignloop": {"default_model": "probe"}})


def test_paid_seats_are_paid_engines() -> None:
    loop = _parse({"paidloop": {"models": ["claudeloop", "codexloop"]}}).paidloop
    path = "loop_services.paidloop.models"

    assert loop.effective_models(PAID) == ("claudeloop", "codexloop")
    for engine in ("bogus", "sovereignloop"):
        _refused({"paidloop": {"models": [engine]}}, path, f"{engine} is not an engine id")
    for engine in ("gptossloop", "qwenloop", "claudeloop-local"):
        _refused(
            {"paidloop": {"models": [engine]}},
            path,
            f"{engine} is a sovereignloop engine, not a paid one (sub-doctrine 8.b)",
        )
    with pytest.raises(ConfigError, match="paidloop's default adapter is claudeloop"):
        _parse({"paidloop": {"default_model": "x"}})
    with pytest.raises(ConfigError, match="model_context is sovereignloop's"):
        _parse({"paidloop": {"model_context": {}}})


def test_context_and_declarations_follow_the_models() -> None:
    config = _parse(
        {
            "sovereignloop": {
                "models": ["a:1", "gpt-oss:20b"],
                "default_model": "a:1",
                "model_context": {"a:1": 8},
            }
        }
    )
    loop = config.for_loop(SOVEREIGN)

    assert [loop.context_for(m) for m in ("a:1", "gpt-oss:20b", "other")] == [8, 131_072, 32_768]
    assert [(d.name, d.context_window) for d in loop.declarations()] == [
        ("a:1", 8),
        ("gpt-oss:20b", 131_072),
    ]
    assert [d.name for d in LoopServicesConfig().sovereignloop.declarations()] == [
        SovereignModel.default_sovereign_tag()
    ]
    assert config.for_loop(PAID).declarations() == ()
    where = "loop_services.sovereignloop.model_context"
    _refused(
        {"sovereignloop": {"model_context": 1}}, where, "must be a table of model = context window"
    )
    _refused(
        {"sovereignloop": {"model_context": {"z": 1}}}, f"{where}.z", "z is not a declared model"
    )


def test_a_seat_overrides_capacity_and_must_be_declared() -> None:
    loop = _parse(
        {
            "paidloop": {
                "capacity": 2,
                "models": ["claudeloop", "codexloop"],
                "seats": {"claudeloop": {"prefetch": 5}, "codexloop": {}},
            }
        }
    ).paidloop

    assert (loop.prefetch_for("claudeloop"), loop.prefetch_for("codexloop")) == (5, 2)
    assert loop.seats["codexloop"] == SeatConfig()
    seats = "loop_services.paidloop.seats"
    _refused({"paidloop": {"seats": 1}}, seats, "must be a table of seat tables")
    _refused({"paidloop": {"seats": {"claudeloop": 1}}}, f"{seats}.claudeloop", "must be a table")
    _refused(
        {"paidloop": {"seats": {"codexloop": {}}}},
        f"{seats}.codexloop",
        "codexloop is not a declared seat of paidloop",
    )
    _refused(
        {"paidloop": {"seats": {"claudeloop": {"x": 1}}}},
        f"{seats}.claudeloop.x",
        "unknown key 'x'",
    )
    for wrong in (0, 65):
        _refused(
            {"paidloop": {"seats": {"claudeloop": {"prefetch": wrong}}}},
            f"{seats}.claudeloop.prefetch",
            "must be an integer from 1 to 64",
        )


def test_the_default_model_is_the_8d_designation() -> None:
    assert LoopServicesConfig().sovereignloop.default_model == OllamaChat.DEFAULT_OLLAMA_MODEL
    assert LoopConfig.DEFAULT_MODEL_CONTEXT == Config.DEFAULT_LOCAL_CONTEXT_WINDOW


def test_values_satisfy_their_interfaces() -> None:
    config = LoopServicesConfig()

    assert isinstance(config, LoopServicesConfigInterface)
    assert isinstance(config.paidloop, LoopConfigInterface)
    assert isinstance(LoopServicesConfigParser(), LoopServicesConfigParserInterface)


def test_environment_overrides_win_and_an_empty_value_is_unset() -> None:
    data: dict[str, Any] = {"project": {"name": "x"}, "loop_services": {"root": "/file"}}
    ConfigLoader.apply_env_overrides(
        data, environ={"VIBEY_LOOP_SERVICES_ROOT": "", "VIBEY_LOOP_SERVICES_STATE_DIR": "/state"}
    )
    parsed = Config.parse_config(data).loop_services
    assert (parsed.root, parsed.state_dir) == ("/file", "/state")

    ConfigLoader.apply_env_overrides(data, environ={"VIBEY_LOOP_SERVICES_ROOT": "/work"})
    assert Config.parse_config(data).loop_services.root == "/work"
