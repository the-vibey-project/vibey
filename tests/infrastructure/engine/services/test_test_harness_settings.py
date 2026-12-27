# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The harness's keys resolve without a vibey.toml, the environment first (#449, 8.e)."""

import socket
from datetime import timedelta
from pathlib import Path

import pytest

from vibey.domain.engine.models.test_route_mode import TestRouteMode as _RouteMode
from vibey.domain.engine.models.vibey_error import VibeyError
from vibey.domain.engine.services.config import Config
from vibey.domain.engine.services.test_harness_config import TestHarnessConfig as _Keys
from vibey.infrastructure.engine.models import test_harness_not_configured as not_configured
from vibey.infrastructure.engine.services import test_harness_settings as hs
from vibey.infrastructure.engine.services.instance_name import InstanceName
from vibey.infrastructure.engine.services.interfaces import (
    instance_name_interface,
    test_harness_settings_interface,
)

_HOME = {"HOME": "/h"}


def _resolve(environ: dict[str, str], table: str | None = None) -> hs.TestHarnessSettings:
    config = (
        None
        if table is None
        else Config.load_config_from_string(f'[project]\nname = "x"\n[test_harness]\n{table}')
    )
    return hs.TestHarnessSettings.from_sources(config, environ, hostname="Box.local")


def test_defaults_without_a_config() -> None:
    settings = _resolve(_HOME)
    keys = _Keys()

    assert settings.state_dir == Path("/h/.local/state/vibey/test-harness")
    assert settings.instance == "box-local"
    assert settings.backend == keys.backend and settings.root == Path(keys.root)
    assert settings.command == keys.command
    assert settings.coverage_command == keys.coverage_command
    assert settings.base_env.patterns == keys.base_env
    assert settings.pass_env.patterns == keys.pass_env
    assert settings.database_env == keys.database_env
    assert settings.tree_exclude == keys.tree_exclude
    assert settings.pass_ttl == timedelta(days=1)
    assert settings.fail_ttl == timedelta(minutes=15)
    assert settings.retention == timedelta(days=14)
    assert settings.route_engines is _RouteMode.QUEUE
    for name in (
        "run_bound_seconds",
        "queue_wait_seconds",
        "wait_seconds",
        "output_tail_bytes",
        "delivery_limit",
        "reconcile_interval_seconds",
        "engine_wait_seconds",
    ):
        assert getattr(settings, name) == getattr(keys, name), name


def test_config_values_are_resolved() -> None:
    settings = _resolve(
        _HOME,
        'state_dir = "/var/harness"\nroot = "/srv"\ninstance = "ci"\nroute_engines = "queue"\n'
        "pass_ttl_seconds = 5\nretention_days = 2",
    )

    assert settings.state_dir == Path("/var/harness") and settings.root == Path("/srv")
    assert settings.instance == "ci" and settings.route_engines is _RouteMode.QUEUE
    assert settings.pass_ttl == timedelta(seconds=5)
    assert settings.retention == timedelta(days=2)


@pytest.mark.parametrize(
    ("variable", "key", "from_file", "from_env", "expected_file", "expected_env"),
    [
        ("VIBEY_HARNESS_BACKEND", "backend", '"local"', "rabbitmq", "local", "rabbitmq"),
        ("VIBEY_HARNESS_STATE_DIR", "state_dir", '"/f"', "/e", Path("/f"), Path("/e")),
        ("VIBEY_HARNESS_ROOT", "root", '"/f"', "/e", Path("/f"), Path("/e")),
        ("VIBEY_HARNESS_INSTANCE", "instance", '"f"', "e", "f", "e"),
        ("VIBEY_HARNESS_WAIT_SECONDS", "wait_seconds", "5", "6", 5, 6),
    ],
)
def test_env_beats_config_beats_default(
    variable: str,
    key: str,
    from_file: str,
    from_env: str,
    expected_file: object,
    expected_env: object,
) -> None:
    table = f"{key} = {from_file}"

    assert getattr(_resolve(_HOME, table), key) == expected_file
    assert getattr(_resolve({**_HOME, variable: from_env}, table), key) == expected_env


def test_blank_env_values_are_unset() -> None:
    blank = {
        name: "  "
        for name in (
            "VIBEY_HARNESS_BACKEND",
            "VIBEY_HARNESS_STATE_DIR",
            "VIBEY_HARNESS_ROOT",
            "VIBEY_HARNESS_INSTANCE",
            "VIBEY_HARNESS_WAIT_SECONDS",
        )
    }

    assert _resolve({**_HOME, **blank}) == _resolve(_HOME)


@pytest.mark.parametrize(
    ("variable", "value"),
    [
        ("VIBEY_HARNESS_BACKEND", "nope"),
        ("VIBEY_HARNESS_WAIT_SECONDS", "soon"),
        ("VIBEY_HARNESS_WAIT_SECONDS", "0"),
        ("VIBEY_HARNESS_ROOT", "relative"),
    ],
)
def test_bad_env_values_name_the_variable(variable: str, value: str) -> None:
    with pytest.raises(ValueError, match=f"^{variable}: "):
        _resolve({**_HOME, variable: value})


def test_state_dir_follows_xdg_then_home() -> None:
    xdg = _resolve({**_HOME, "XDG_STATE_HOME": "/x"})
    relative = _resolve({**_HOME, "XDG_STATE_HOME": "x"})
    homeless = _resolve({})

    assert xdg.state_dir == Path("/x/vibey/test-harness")
    assert relative.state_dir == Path("/h/.local/state/vibey/test-harness")
    assert homeless.state_dir == Path.home() / ".local" / "state" / "vibey" / "test-harness"


def test_tilde_state_dir_expands_against_the_given_home() -> None:
    assert _resolve(_HOME, 'state_dir = "~/x"').state_dir == Path("/h/x")


@pytest.mark.parametrize(
    ("raw", "name"),
    [
        ("Adams-MacBook.local", "adams-macbook-local"),
        ("___", "localhost"),
        ("a" * 70, "a" * 63),
        ("a" * 62 + "-bc", "a" * 62),
    ],
)
def test_instance_sanitize_table(raw: str, name: str) -> None:
    assert InstanceName.sanitize(raw) == name


def test_the_host_name_is_read_when_none_is_given() -> None:
    settings = hs.TestHarnessSettings.from_sources(None, _HOME)

    assert settings.instance == InstanceName.sanitize(socket.gethostname())


def test_lock_path_is_under_the_state_dir() -> None:
    assert _resolve(_HOME).lock_path == _resolve(_HOME).state_dir / "machine.lock"


def test_not_configured_is_a_vibey_error() -> None:
    assert issubclass(not_configured.TestHarnessNotConfigured, VibeyError)


def test_settings_satisfy_their_interfaces() -> None:
    assert isinstance(_resolve(_HOME), test_harness_settings_interface.TestHarnessSettingsInterface)
    assert isinstance(InstanceName(), instance_name_interface.InstanceNameInterface)
