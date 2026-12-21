# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""configure_transports: code params, env-flag fallback, precedence, idempotency."""

from __future__ import annotations

import logging
import os

from vibey.infrastructure.bootstrap.services.transports import Transports


def _console_handlers() -> int:
    from vibey.infrastructure.bootstrap.services.transports import Transports

    return 1 if "console" in Transports._active else 0


def test_code_param_on_off() -> None:
    Transports.configure_transports(console=True)
    assert Transports.list_transports()["console"]["enabled"] is True
    Transports.configure_transports(console=False)
    assert Transports.list_transports()["console"]["enabled"] is False


def test_env_flag_fallback_disables_console() -> None:
    os.environ["CONSOLE_LOGGING_ENABLED"] = "0"
    Transports.configure_transports()  # no explicit param -> env wins
    assert Transports.list_transports()["console"]["enabled"] is False


def test_env_flag_default_console_on() -> None:
    Transports.configure_transports()  # nothing set -> console default True
    assert Transports.list_transports()["console"]["enabled"] is True


def test_code_param_overrides_env() -> None:
    os.environ["CONSOLE_LOGGING_ENABLED"] = "1"
    Transports.configure_transports(console=False)  # explicit False beats env "1"
    assert Transports.list_transports()["console"]["enabled"] is False


def test_sumo_enabled_via_env(monkeypatch) -> None:
    os.environ["SUMO_LOGIC_COLLECTOR_URL"] = "https://example.test/receiver"
    os.environ["SUMO_LOGIC_LOGGING_ENABLED"] = "1"
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: _fake_resp())
    Transports.configure_transports()
    try:
        assert Transports.list_transports()["sumo_logic"]["enabled"] is True
    finally:
        Transports.configure_transports(sumo_logic=False)


def test_panther_enabled_via_env(monkeypatch) -> None:
    os.environ["PANTHER_API_HOST"] = "https://panther.test"
    os.environ["PANTHER_LOG_SOURCE_ID"] = "src"
    os.environ["PANTHER_LOG_SOURCE_TOKEN"] = "tok"
    os.environ["PANTHER_LOGGING_ENABLED"] = "1"
    Transports.configure_transports()
    try:
        assert Transports.list_transports()["panther"]["enabled"] is True
    finally:
        Transports.configure_transports(panther=False)


def test_file_enabled_via_env(tmp_path, monkeypatch) -> None:
    os.environ["FILE_LOG_PATH"] = str(tmp_path / "app.jsonl")
    os.environ["FILE_LOGGING_ENABLED"] = "1"
    Transports.configure_transports()
    try:
        assert Transports.list_transports()["file"]["enabled"] is True
    finally:
        Transports.configure_transports(file=False)

    Transports.configure_transports(console=True)
    root = logging.getLogger()
    n = len(root.handlers)
    Transports.configure_transports(console=True)
    Transports.configure_transports(console=True)
    assert len(root.handlers) == n
    assert _console_handlers() == 1


class _fake_resp:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False
