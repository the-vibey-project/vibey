# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests for ``vibey.infrastructure.bootstrap.services.bootstrap_bootstrap``."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

from vibey.infrastructure.bootstrap.services.bootstrap_bootstrap import BootstrapBootstrap


@pytest.fixture(autouse=True)
def _reset(monkeypatch: pytest.MonkeyPatch) -> None:
    BootstrapBootstrap._reset_bootstrap_state()
    yield
    BootstrapBootstrap._reset_bootstrap_state()


def test_ensure_bootstrap_idempotent_with_mock(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("USE_MOCK_BOOTSTRAP", "true")
    BootstrapBootstrap.ensure_bootstrap()
    assert BootstrapBootstrap.bootstrap_initialized() is True
    BootstrapBootstrap.ensure_bootstrap()  # no-op
    assert BootstrapBootstrap.bootstrap_initialized() is True


def test_ensure_bootstrap_mock_short_circuits_initialize(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("USE_MOCK_BOOTSTRAP", "true")
    runs: list[str] = []
    BootstrapBootstrap.ensure_bootstrap(lambda: runs.append("run"))
    assert runs == []


def test_ensure_bootstrap_initializes_the_application_by_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """With no `initialize` given, it is the application bootstrap's, here a stand-in module."""
    monkeypatch.delenv("USE_MOCK_BOOTSTRAP", raising=False)
    runs: list[str] = []
    name = "vibey.infrastructure.bootstrap.services.application_bootstrap"
    stand_in = ModuleType(name)
    stand_in.ApplicationBootstrap = SimpleNamespace(  # type: ignore[attr-defined]
        initialize_application=lambda: runs.append("run")
    )
    monkeypatch.setitem(sys.modules, name, stand_in)

    BootstrapBootstrap.ensure_bootstrap()

    assert runs == ["run"]
    assert BootstrapBootstrap.bootstrap_initialized() is True


def test_load_local_settings_skips_underscore_keys(tmp_path: Path) -> None:
    p = tmp_path / "local.settings.json"
    p.write_text(json.dumps({"Values": {"_COMMENT": "x", "FOO_TEST": "bar"}}))
    os.environ.pop("FOO_TEST", None)
    os.environ.pop("_COMMENT", None)
    loaded = BootstrapBootstrap.load_local_settings(p)
    assert os.environ.get("FOO_TEST") == "bar"
    assert "_COMMENT" not in os.environ
    assert loaded == 1


def test_load_local_settings_never_overrides_existing(tmp_path: Path) -> None:
    p = tmp_path / "local.settings.json"
    p.write_text(json.dumps({"Values": {"PRESERVED_KEY_TEST": "fromfile"}}))
    os.environ["PRESERVED_KEY_TEST"] = "preserved"
    try:
        BootstrapBootstrap.load_local_settings(p)
        assert os.environ["PRESERVED_KEY_TEST"] == "preserved"
    finally:
        os.environ.pop("PRESERVED_KEY_TEST", None)


def test_load_local_settings_missing_file_silent() -> None:
    assert BootstrapBootstrap.load_local_settings("/tmp/nonexistent.json") == 0


def test_load_local_settings_bad_json_silent(tmp_path: Path) -> None:
    p = tmp_path / "bad.json"
    p.write_text("not json")
    assert BootstrapBootstrap.load_local_settings(p) == 0
